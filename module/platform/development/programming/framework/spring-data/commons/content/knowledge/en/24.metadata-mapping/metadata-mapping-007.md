# TypeInformation, Generics, Collections, and Maps

A property declared as `List<Product>` carries more information than the `List.class` type alone. The mapping infrastructure needs to know not only that it is a collection, but also what the element type is. With `Map<String, List<Product>>`, it needs to distinguish the key type, the value type, and the element type inside the value.

Spring Data Commons provides `TypeInformation<T>` to represent and resolve such type information. This abstraction enables metadata to preserve generic context instead of operating only on raw classes. However, it does not arbitrarily recover information no longer present in the Java declaration, nor does it replace each store's mapping mechanism.

This lesson focuses on reading property types, resolving generics across inheritance, handling collections, arrays, and maps, and distinguishing Java types from actual storage capabilities.

## 1. Why Class Alone Is Not Enough

Consider the declarations:

```java
List<Product> products;
List<String> labels;
Map<String, Product> byCode;
```

Looking solely at raw classes, the first two properties both have type `List`. `Map.class` also does not reveal whether the key is String or the value is Product.

Java has type erasure, but that does not mean all generic information in declared code disappears. Generic signatures of fields, methods, or superclasses can still be reflected and resolved in an appropriate context.

Distinguish between:

| Information Source | What Can Be Known? |
| --- | --- |
| `object.getClass()` of a regular list | Runtime class, such as ArrayList |
| `List.class` | Raw List interface |
| Field declared as `List<Product>` | Raw type and generic argument in the declaration |
| A subclass fixing superclass parameters | How the superclass type variable binds to a concrete type |

`TypeInformation` exists to utilize and resolve that available information. It does not guess a list's type by inspecting the first element, so it can still describe the property even when the collection is empty or no instance exists yet.

## 2. APIs to Know

The interface resides in the package:

```java
import org.springframework.data.util.TypeInformation;
```

Example creating metadata from a domain class:

```java
TypeInformation<Catalog> catalogType = TypeInformation.of(Catalog.class);
```

Commonly used operations:

| Method | Role |
| --- | --- |
| `getType()` | Retrieves the raw class of the type under inspection |
| `getProperty(name)` | Finds type information of a property; may not find it |
| `getRequiredProperty(name)` | Finds a required property; throws an error if not found |
| `isCollectionLike()` | Identifies collection-like types supported by the implementation, including common cases like List, Set, and array |
| `isMap()` | Identifies map types |
| `getComponentType()` | Retrieves the collection/array element type or map key type |
| `getMapValueType()` | Retrieves the map value type |
| `getActualType()` | Retrieves the meaningful type past one container level: collection/array element or map value |
| `getTypeArguments()` | Retrieves the generic arguments of the type in the current context |
| `getSuperTypeInformation(superType)` | Inspects type information at a matching supertype, preserving generic context |

Methods returning component, map value, or actual types may not provide the type the caller expects if metadata is insufficient. Do not chain method calls on a nullable result without handling the corresponding contract.

The API also provides required variants for component and map value. Use them only when the type structure has been checked or guaranteed by the component's contract; the required variant does not manufacture missing generic information.

### The Most Common Pitfall

For maps:

```text
getComponentType() -> KEY type
getMapValueType()  -> VALUE type
getActualType()   -> VALUE type
```

Do not use a map's component type as if it were the value type.

## 3. Illustrative Model for the Examples

The following classes are POJOs to illustrate Java type introspection. They do not need to be saved to a store in order to read `TypeInformation`.

```java
import java.math.BigDecimal;

public class Product {
    private String code;
    private BigDecimal price;
}
```

```java
import java.util.List;
import java.util.Map;
import java.util.Set;

public class Catalog {
    private Product featured;
    private List<Product> products;
    private Set<String> labels;
    private Product[] recent;
    private Map<String, Product> byCode;
    private Map<String, List<Product>> groups;
    private List<List<Product>> matrix;
}
```

You do not need to instantiate `Catalog` and assign real data to inspect the types declared on these fields. Reading type metadata is distinct from accessing field values on an object.

Subsequent snippets assume the classes are in scope to reference one another and `TypeInformation` has been imported.

## 4. Reading Properties and Raw Types

```java
TypeInformation<Catalog> catalogType = TypeInformation.of(Catalog.class);

TypeInformation<?> featuredType =
    catalogType.getRequiredProperty("featured");

TypeInformation<?> productsType =
    catalogType.getRequiredProperty("products");

Class<?> featuredClass = featuredType.getType();
Class<?> productsClass = productsType.getType();
```

Meaning of the results:

```text
featuredClass = Product.class
productsClass = List.class
```

`productsType` still holds the context to continue extracting the element type. However, `productsType.getType()` is only the raw class, so it cannot distinguish `List<Product>` from `List<String>` using that value alone.

### Nullable vs. Required When Looking Up Properties

```java
TypeInformation<?> missing = catalogType.getProperty("unknownProperty");
```

When a property is not found, the method may return null. If the property is a mandatory requirement of the utility, use `getRequiredProperty(...)` to make the assumption explicit rather than letting a null error surface later.

The name here is the Java property name. It is not an SQL column name, projection alias, or physical field name renamed by the store.

### Scalar Nested Properties

You can traverse through a structured object:

```java
TypeInformation<?> codeType =
    catalogType.getRequiredProperty("featured.code");
```

This path goes from `Catalog.featured` to `Product.code`. For collections and maps, make the step into element or value explicit instead of assuming every form of property path automatically strips every container layer.

## 5. Collections and Arrays: Extracting the Element Type

### 5.1. List and Set

```java
TypeInformation<?> productsType =
    catalogType.getRequiredProperty("products");

if (productsType.isCollectionLike()) {
    TypeInformation<?> elementType = productsType.getRequiredComponentType();
    Class<?> elementClass = elementType.getType();
}
```

In the given model, the element is `Product`. Similarly, the component type of `Set<String>` is `String`.

`isCollectionLike()` is the classification step. `getComponentType()` or its required variant is the step that retrieves element type information. Knowing the raw type is List is not enough to know whether the concrete element type has been resolved.

### 5.2. Arrays

```java
TypeInformation<?> recentType =
    catalogType.getRequiredProperty("recent");

TypeInformation<?> recentElement = recentType.getRequiredComponentType();
```

For `Product[]`, the component type is Product. For primitive arrays, the component type can be the corresponding primitive class; do not equate every element type with a regular reference object class.

### 5.3. Continuing to Read Element Properties

To find the type of the `code` property of elements in `products`:

```java
TypeInformation<?> productType = catalogType
    .getRequiredProperty("products")
    .getRequiredComponentType();

TypeInformation<?> codeType = productType.getRequiredProperty("code");
```

This snippet clearly shows two steps: stepping into the List element, then reading the Product property. It does not depend on whether the collection contains data.

## 6. Maps Have Two Independent Type Branches

With `Map<String, Product>`:

```java
TypeInformation<?> mapType =
    catalogType.getRequiredProperty("byCode");

if (!mapType.isMap()) {
    throw new IllegalStateException("Expected Map type");
}

TypeInformation<?> keyType = mapType.getRequiredComponentType();
TypeInformation<?> valueType = mapType.getRequiredMapValueType();
```

Meaning:

```text
mapType.getType() = Map.class
keyType.getType() = String.class
valueType.getType() = Product.class
```

A map should not be treated like a collection with only one element type. If a metadata tool only keeps the "component" of every container, it can accidentally keep String and lose Product.

### Map Values Can Also Be Containers

With `Map<String, List<Product>>`:

```java
TypeInformation<?> groupsType =
    catalogType.getRequiredProperty("groups");

TypeInformation<?> groupKeyType = groupsType.getRequiredComponentType();
TypeInformation<?> groupValueType = groupsType.getRequiredMapValueType();
TypeInformation<?> productType = groupValueType.getRequiredComponentType();
```

Corresponding structure:

```text
Map
├── key: String
└── value: List
    └── element: Product
```

`groupValueType.getType()` is `List.class`, not Product.class. To reach Product, you must unwrap one more collection level.

Do not use arbitrary indices in `getTypeArguments()` to replace all map operations. For subclasses with their own generics, the subclass's argument order is not guaranteed to match the key/value positions of the Map it inherits from.

## 7. getActualType Traverses Only One Structural Level

`getActualType()` is convenient when you want the contained type without writing separate map and collection branches. However, that convenience does not mean it flattens the entire nested structure.

With concrete declarations and sufficient metadata:

| Inspected Type | Component Type | Map Value Type | Actual Type After One Level |
| --- | --- | --- | --- |
| `Product` | No element meaning | None | Product |
| `List<Product>` | Product | None | Product |
| `Product[]` | Product | None | Product |
| `Map<String, Product>` | String | Product | Product |
| `Map<String, List<Product>>` | String | List<Product> | List<Product> |
| `List<List<Product>>` | List<Product> | None | List<Product> |

For maps, actual type helps descend into the value, but it does not replace key information. If building a metadata tree, keep both branches rather than merely looping `getActualType()` and discarding intermediate types.

### Do Not Equate Every Wrapper with a Collection

Do not assume an arbitrary wrapper type, a reactive publisher, or a custom type unwraps the same way as List. Check the container-recognition capabilities and specialized abstractions provided by the version and module in use.

When writing a utility solely for List, Set, array, and Map, state that scope explicitly instead of promising to handle every type that can hold a value.

## 8. Preserving Generic Context Across Inheritance

Consider a generic class:

```java
import java.util.List;
import java.util.Map;

public class Envelope<T> {
    private List<T> entries;
    private Map<String, T> byCode;
}
```

A subclass fixing T:

```java
public class ProductEnvelope extends Envelope<Product> {
}
```

Reading types in the subclass context:

```java
TypeInformation<ProductEnvelope> envelopeType =
    TypeInformation.of(ProductEnvelope.class);

TypeInformation<?> entriesType =
    envelopeType.getRequiredProperty("entries");

TypeInformation<?> entryType = entriesType.getRequiredComponentType();

TypeInformation<?> indexedValueType = envelopeType
    .getRequiredProperty("byCode")
    .getRequiredMapValueType();
```

The subclass information allows binding T to Product. If you only use raw `Envelope.class`, the context fixing T as Product is no longer provided by that call.

### Inspecting the Supertype in the Resolved Context

```java
TypeInformation<?> baseType =
    envelopeType.getSuperTypeInformation(Envelope.class);

if (baseType != null) {
    List<TypeInformation<?>> arguments = baseType.getTypeArguments();
}
```

This snippet requires importing `java.util.List`. The intent is to inspect Envelope as part of ProductEnvelope, rather than creating new metadata for raw Envelope and expecting to know T for every subclass.

This is also why you should not turn an already-resolved `TypeInformation` into `getType()` and then recreate TypeInformation from the raw class without accounting for context loss. A raw class does not carry all the generic information of the previous metadata object.

### Map Inheriting Generics

```java
import java.util.LinkedHashMap;

public class ProductIndex extends LinkedHashMap<String, Product> {
    private static final long serialVersionUID = 1L;
}
```

It can be analyzed as a map through supertype information:

```java
TypeInformation<ProductIndex> indexType =
    TypeInformation.of(ProductIndex.class);

TypeInformation<?> keyType = indexType.getRequiredComponentType();
TypeInformation<?> valueType = indexType.getRequiredMapValueType();
```

The ProductIndex class does not declare two generic parameters of its own. Therefore, do not design algorithms assuming "every map always has two direct elements in getTypeArguments of the inspected class." Using the map API expresses the intent to resolve key and value accurately.

## 9. Raw Types, Wildcards, and Unbound Type Variables

`TypeInformation` cannot recreate a concrete contract that the declaration does not supply.

### 9.1. Raw Collections

```java
@SuppressWarnings("rawtypes")
public class LegacyCatalog {
    private List products;
}
```

This declaration does not state that elements are Product. Even if all current data happens to hold Product, type metadata must not treat that as evidence of a generic declaration.

Depending on the declaration form and resolution, a result may only reflect Object or fail to supply the component the caller expects. The rule to keep is never turning unknown information into a concrete domain type via arbitrary casts.

### 9.2. Wildcards

```java
List<?> unknownItems;
List<? extends Product> productViews;
List<? super Product> productTargets;
```

These declarations express different bounds:

| Declaration | What Must Not Be Inferred |
| --- | --- |
| `List<?>` | Cannot know a specific domain element type from the wildcard alone |
| `List<? extends Product>` | Knows the upper bound, not that every element has exact runtime class Product |
| `List<? super Product>` | Do not equate read element type with exact Product just because of a Product lower bound |

The type resolved from a bound by a tool must be understood as contextual bound information. It does not enumerate all actual subtypes that may appear in data.

### 9.3. Unbound Type Variables

If a component receives only the raw class of `Envelope<T>` with no context binding T to Product, it cannot default T to Product.

When T has a bound, metadata may reveal the bound or information resolved from it. A bound does not mean a single concrete subtype is known for every instance.

### 9.4. Generics Do Not Validate Runtime Data

A collection populated with wrong-typed data via a raw API or unsafe operations can still disagree with declared metadata. TypeInformation does not traverse individual elements to validate them.

It also does not guarantee the collection is non-null, non-empty, or free of null elements. Those requirements belong to validation, mapping, and corresponding business rules.

## 10. Using Together with Mapping Metadata

In Spring Data infrastructure, a `PersistentProperty` can supply type information:

```java
TypeInformation<?> propertyType = persistentProperty.getTypeInformation();
```

`persistentProperty` is property metadata managed by the module. From there, a shared component can classify:

```java
if (propertyType.isMap()) {
    TypeInformation<?> keyType = propertyType.getComponentType();
    TypeInformation<?> valueType = propertyType.getMapValueType();
    // Keep both key and value branches per the component's contract.
} else if (propertyType.isCollectionLike()) {
    TypeInformation<?> elementType = propertyType.getComponentType();
    // Handle element type if resolvable.
} else {
    Class<?> scalarType = propertyType.getType();
    // Handle non-container type within the supported scope.
}
```

Putting a separate map branch makes the intent clear: maps have keys and values. For any nullable result, real code must decide whether to permit unknown types, require extra configuration, or report an error.

### Java Type Does Not Prove Storage Capability

Being able to introspect `Map<UUID, Product>` does not mean every store can automatically persist that map with UUID keys using the same representation. Having metadata for a nested collection does not mean every module maps it directly to the same storage structure.

Separate four questions:

1. What type structure does the Java declaration describe?
2. How does the module's mapping metadata recognize the properties?
3. Do converters support transforming those values?
4. How does the store represent keys, values, collections, and relationships?

`TypeInformation` primarily answers the first question and supports infrastructure in later steps. It does not create converters, schemas, joins, or queries on its own.

A successfully introspected POJO is also not yet an entity registered by the module. TypeInformation of a DTO and mapping metadata of an entity serve different purposes.

## 11. Designing Type-Reading Utilities with Clear Contracts

Suppose a component only accepts collections whose element type is more specific than Object. That requirement can be expressed as:

```java
import java.util.Objects;

import org.springframework.data.util.TypeInformation;

public final class CollectionTypes {

    private CollectionTypes() {
    }

    public static TypeInformation<?> requireSpecificElement(
            TypeInformation<?> type) {

        Objects.requireNonNull(type, "Missing type information");

        if (type.isMap() || !type.isCollectionLike()) {
            throw new IllegalArgumentException(
                "Requires a collection or array within the supported scope"
            );
        }

        TypeInformation<?> component = type.getComponentType();

        if (component == null || component.getType().equals(Object.class)) {
            throw new IllegalStateException(
                "Requires an element type more specific than Object"
            );
        }

        return component;
    }
}
```

This is a policy of the utility, not a rule that `List<Object>` is always an invalid Java declaration. Another component might allow Object or preserve the unknown state for later handling.

Usage:

```java
TypeInformation<?> productType = CollectionTypes.requireSpecificElement(
    catalogType.getRequiredProperty("products")
);
```

The utility does not assert that every runtime value is a Product, does not validate data, and does not unwrap all nested collections. It only checks one type level according to its published contract.

### When Building a General Type Tree

If you want to traverse recursively, preserve intermediate structures and handle cycles. A domain type may reference itself or reference across multiple classes and loop back.

Also avoid marking visited nodes solely by raw class when the task must distinguish `List<Product>` from `List<String>`. Both structures share the same raw class yet have different generic contexts. Tracking keys should reflect enough type information that the tool needs to preserve, along with an appropriate depth limit.

Do not flatten maps by following only values if the goal is to describe schemas or converters for both keys and values.

## 12. Common Errors

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| All Lists treated as the same type | Keeping only getType or Class | Keep resolved TypeInformation of the property |
| Map value misread as String | Using component type of Map<String, Product> | Use getMapValueType for values |
| Map nesting List treated as Product immediately | Assuming getActualType flattens the entire structure | Step level by level: map value then collection element |
| Generic T remains unspecific | Creating metadata from raw superclass | Use subclass context or declaration source with generic info |
| Empty collection treated as untyped | Inferring type from runtime data | Read declaration via metadata instead of picking first element |
| Raw List forced into List<Product> | Treating Object or missing info as a known domain type | Publish policy for unknown types; avoid casts that mask issues |
| Map subclass lacks two direct type arguments | Assuming subclass parameters match Map directly | Use key/value APIs and supertype information |
| Store property alias not found | Using physical name instead of Java property name | Distinguish TypeInformation from storage field name metadata |
| Introspection succeeds but converter fails | Equating type structure with mapping capability | Check conversions and store-specific rules |
| Type tree traversal loops infinitely | Not handling recursive references | Track inspected types and bound traversal scope |

Do not catch all type-resolution errors and fall back to returning Product.class. An assumption failure must remain explicit rather than becoming seemingly valid metadata that misleads converters or queries.

## 13. Self-Practice to Compare Results

Use the models above to verify each case in turn:

| Scenario | What to Observe |
| --- | --- |
| Scalar Product | Raw type and actual type both represent Product |
| List<Product> and Set<String> | Distinguish raw collection from component type |
| Product array | Component is read from array structure |
| Map<String, Product> | Component is key; map value and actual type are Product |
| Map<String, List<Product>> | Preserves all three levels: Map, List, and Product |
| List<List<Product>> | One getActualType call does not reach the inner Product |
| ProductEnvelope extends Envelope<Product> | Type variable is resolved in the subclass context |
| Raw Envelope or raw List | Does not fabricate unprovided concrete generics |
| ProductIndex extending Map with fixed generics | Key/value understood through inheritance |
| Property with wildcard | Do not confuse bound with exact runtime class of every element |
| POJO without store annotations | Java types can be read, without implying persistence capability |

Using TypeInformation effectively means preserving generic context at each step, clearly distinguishing collection elements from map keys/values, and recognizing when information is insufficient. After type resolution, the module's mapping and converters decide how that Java structure is stored, read, and queried on the actual data store.
