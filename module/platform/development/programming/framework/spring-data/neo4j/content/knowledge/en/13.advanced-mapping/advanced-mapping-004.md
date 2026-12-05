# @CompositeProperty, Prefix, Delimiter, and Property Flattening Rules

## Lesson Objectives

After this lesson, you will be able to:

- Explain how Spring Data Neo4j maps a `Map` into multiple properties on a node or relationship.
- Use `@CompositeProperty` to configure `prefix` and `delimiter`.
- Predict property names stored in Neo4j from the field name and `Map` keys.
- Design multiple groups of dynamic properties without name collisions.
- Query, index, and maintain composite properties intentionally.

## 1. What Problem Does a Composite Property Solve?

In an application, some groups of attributes are not completely fixed for each entity type. For example, a customer profile might contain extensible fields such as language, time zone, registration channel, or external system codes. These attribute groups are naturally represented as a `Map` in Java.

If a `Map` were stored as a nested value, the model would not fit how Neo4j stores properties: node and relationship properties are single values or lists of supported values, not an arbitrary nested `Map`. Spring Data Neo4j (SDN) provides `@CompositeProperty` to flatten `Map` entries into individual properties on a node or relationship.

For example, the Java `Map`:

```java
Map<String, Object> contact = Map.of(
    "city", "Ho Chi Minh City",
    "postalCode", "700000"
);
```

is flattened into separate properties. For instance, a Cypher statement might write them as follows:

```cypher
CREATE (c:Customer)
SET c.`contact.city` = "Ho Chi Minh City",
    c.`contact.postalCode` = "700000"
```

In Cypher, property names containing dots must be enclosed in backticks when written directly, such as ``c.`contact.city` ``. The data is not stored as a nested `Map` property named `contact`; each entry becomes an individual property.

`@CompositeProperty` is useful when the set of keys can vary with data, while the application still wants to query each value as a regular Neo4j property.

## 2. How @CompositeProperty Works

The `@CompositeProperty` annotation is placed on the field to be mapped as a `Map`. Each key of the `Map` is combined with a prefix and a delimiter to form a property name on the node or relationship.

Default rules:

- If `prefix` is not configured, SDN uses the Java field name as the prefix.
- If `delimiter` is not configured, the default delimiter is a dot `.`.
- The `Map` key is appended after the prefix and delimiter.
- Values are processed through SDN's conversion mechanism before being written to Neo4j.

Example:

```java
import java.util.Map;

import org.springframework.data.neo4j.core.schema.CompositeProperty;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    @CompositeProperty
    private Map<String, Object> contact = Map.of(
        "city", "Ho Chi Minh City",
        "postalCode", "700000"
    );
}
```

Because the field is named `contact` and uses the default configuration, the keys are flattened into:

| Java Field and Key | Property in Neo4j |
| --- | --- |
| `contact["city"]` | `contact.city` |
| `contact["postalCode"]` | `contact.postalCode` |

You can picture the naming rule as:

```text
propertyName = prefix + delimiter + mapKey
```

With the default configuration, `prefix` is the field name and `delimiter` is a dot.

Note: `@CompositeProperty` does not turn the `Map` into JSON and does not create a child node. It flattens entries into properties on the node or relationship holding that field.

## 3. Configuring prefix

The `prefix` attribute defines the common leading portion before the `Map` key. If omitted or left at its default value, SDN uses the field name as the prefix. When you want Neo4j property names to be independent of the Java field name, you can set an explicit prefix.

```java
@CompositeProperty(prefix = "profile")
private Map<String, Object> details;
```

With the `Map`:

```java
Map.of(
    "language", "vi",
    "timeZone", "Asia/Ho_Chi_Minh"
)
```

the created properties follow the default delimiter rule:

| Key | Property |
| --- | --- |
| `language` | `profile.language` |
| `timeZone` | `profile.timeZone` |

The prefix acts as a namespace for the property group. It is not a node label, does not create a relationship, and does not change the Java field name.

Using an explicit prefix is helpful when:

- The Java field name might change while the property schema must remain stable.
- Multiple maps on the same entity share identical keys.
- You want to group properties by a clear business domain such as `profile`, `billing`, `external`, or `preferences`.

For example, two maps both having the key `status` but using different prefixes:

```java
@CompositeProperty(prefix = "account")
private Map<String, Object> accountAttributes;

@CompositeProperty(prefix = "sync")
private Map<String, Object> synchronizationAttributes;
```

The two keys are mapped to `account.status` and `sync.status`, so they do not overwrite each other.

## 4. Configuring delimiter

The `delimiter` attribute specifies the character or string joining the prefix and the key. By default, the delimiter is a dot `.`. You can change it to an underscore or another string if an existing schema requires it.

```java
@CompositeProperty(
    prefix = "profile",
    delimiter = "_"
)
private Map<String, Object> details;
```

With keys `language` and `timeZone`, the properties are stored as:

- `profile_language`
- `profile_timeZone`

A fuller example:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    @CompositeProperty(
        prefix = "profile",
        delimiter = "_"
    )
    private Map<String, Object> profile;

    @CompositeProperty(
        prefix = "erp",
        delimiter = "_"
    )
    private Map<String, Object> erpAttributes;
}
```

The `profile` map with key `city` creates property `profile_city`; the `erpAttributes` map with key `customerCode` creates property `erp_customerCode`.

| Configuration | Prefix | Delimiter | Key | Property |
| --- | --- | --- | --- | --- |
| Default, field `contact` | `contact` | `.` | `city` | `contact.city` |
| Explicit prefix | `profile` | `.` | `city` | `profile.city` |
| Explicit delimiter | `profile` | `_` | `city` | `profile_city` |
| Custom prefix and delimiter | `external` | `__` | `erpCode` | `external__erpCode` |

Choose a delimiter that aligns with your project's property naming conventions. The delimiter is not a key-escaping mechanism. If keys contain the delimiter or multiple maps produce the same property name after concatenation, standardize keys and prefixes to prevent ambiguity or overwrites.

## 5. Mapping and Reading Data Back Example

Consider a customer entity with several fixed fields and two extensible attribute groups:

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.data.neo4j.core.schema.CompositeProperty;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String name;

    @CompositeProperty(
        prefix = "profile",
        delimiter = "_"
    )
    private Map<String, Object> profile = new HashMap<>();

    @CompositeProperty(
        prefix = "integration",
        delimiter = "_"
    )
    private Map<String, Object> integration = new HashMap<>();

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public void setProfileValue(String key, Object value) {
        profile.put(key, value);
    }

    public void setIntegrationValue(String key, Object value) {
        integration.put(key, value);
    }

    public Map<String, Object> getProfile() {
        return profile;
    }

    public Map<String, Object> getIntegration() {
        return integration;
    }
}
```

When saving a customer with data:

```java
Customer customer = new Customer("C-100", "An");

customer.setProfileValue("city", "Da Nang");
customer.setProfileValue("language", "vi");
customer.setIntegrationValue("erpCode", "ERP-8821");
customer.setIntegrationValue("lastSyncStatus", "SUCCESS");

customerRepository.save(customer);
```

the properties on the node look like:

```cypher
(:Customer {
    id: "C-100",
    name: "An",
    profile_city: "Da Nang",
    profile_language: "vi",
    integration_erpCode: "ERP-8821",
    integration_lastSyncStatus: "SUCCESS"
})
```

When SDN reads the entity, properties with the matching prefixes are reassembled into entries of the `profile` and `integration` maps. The application can work with the maps without manually splitting property names in each service.

To inspect the data directly in Neo4j:

```cypher
MATCH (c:Customer {id: "C-100"})
RETURN c.profile_city AS city,
       c.profile_language AS language,
       c.integration_erpCode AS erpCode,
       c.integration_lastSyncStatus AS syncStatus
```

The returned results are individual properties. This is also how reporting or filtering queries can access known composite values.

## 6. Querying Composite Properties with Cypher

Once a `Map` is flattened into properties, Cypher queries them like normal properties.

For example, finding customers in a city:

```cypher
MATCH (c:Customer)
WHERE c.profile_city = $city
RETURN c.id, c.name, c.profile_city
```

If using the dot delimiter, property names containing dots must be escaped with backticks in Cypher:

```cypher
MATCH (c:Customer)
WHERE c.`contact.city` = $city
RETURN c
```

If the property name needs to be determined dynamically at runtime, you can use Cypher's dynamic property access on Neo4j versions that support it:

```cypher
MATCH (c:Customer)
WHERE c[$propertyName] = $expectedValue
RETURN c
```

The `$propertyName` parameter holds the full property name, such as `profile_city`. Parameterizing a property name is not the same as parameterizing a value; use the dynamic access syntax supported by Cypher rather than concatenating query strings arbitrarily.

You can create an index for a frequently queried composite property:

```cypher
CREATE INDEX customer_profile_city IF NOT EXISTS
FOR (c:Customer)
ON (c.profile_city)
```

Do not automatically create indexes for every dynamic key. Choose keys with stable query semantics and sufficiently high usage frequency. If an attribute becomes an important part of many queries, reports, or constraints, consider promoting it into a dedicated Java field instead of keeping it in a dynamic `Map`.

## 7. Keys, Prefixes, and Delimiters Need Clear Rules

Because property names are formed by string concatenation, key design must be consistent. Several rules should be applied:

- Choose a distinct prefix for each `Map` group on the same node or relationship.
- Use a consistent key naming convention, such as `camelCase` or `snake_case`.
- Normalize keys from external sources before placing them into the `Map`.
- Avoid empty keys, null keys, or keys with uncontrolled whitespace.
- Avoid using the delimiter inside keys unless the system has explicit handling rules.
- Verify concatenated property names so they do not collide with fixed fields or other `Map` groups.
- Do not arbitrarily change `prefix`/`delimiter` after data has already been saved; changing the configuration can cause SDN to look up a different set of properties than what exists in the database.

For example, if you have two maps:

```java
@CompositeProperty(prefix = "profile", delimiter = "_")
private Map<String, Object> profile;

@CompositeProperty(prefix = "profile", delimiter = "_")
private Map<String, Object> preferences;
```

and both contain the key `language`, they both map to the property `profile_language`. One `Map` may overwrite the other's value. Therefore, prefixes must be unique within the scope of a node or relationship.

Similarly, if a regular field already maps to the property `profile_city`, do not let another `Map` produce the same property name. Composite properties do not automatically create a collision-proof namespace.

## 8. Data Types and Map Limitations

By default, `@CompositeProperty` is primarily used with `Map<String, Object>`. SDN also supports enum keys. Values in the `Map` are handled by the existing conversion system, so value types must be convertible to Neo4j-supported property types or have an appropriate converter.

Several points to keep in mind:

- Nested maps are not supported directly. Do not place another `Map` as a value expecting SDN to flatten recursively.
- Not every arbitrary Java object automatically becomes a property group. For custom types, a converter capable of decomposing the object into a `Map` and reconstructing it from a `Map` is required.
- Values must obey Neo4j property type limits. If a value has an unsupported type, convert it before saving.
- Dynamic maps suit extensible data; core structured data should be declared as explicit fields for easier inspection and querying.

If you need to map a custom Java type instead of a `Map`, SDN lets you supply a converter implementing `Neo4jPersistentPropertyToMapConverter` via the `converter` or `converterRef` attribute of `@CompositeProperty`. The converter is responsible for converting the object into a flat `Map` on write and reconstructing the object on read. This enables a more structured Java model while keeping data in Neo4j as flat properties.

## 9. @CompositeProperty Can Be Placed on Relationships

Composite properties are not limited to nodes. A `Map`-based group of attributes can also be stored on a relationship, such as metadata for a link between a customer and a partner account.

```java
import java.util.Map;

import org.springframework.data.neo4j.core.schema.CompositeProperty;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Partnership {

    @RelationshipId
    private Long relationshipId;

    @TargetNode
    private Company company;

    @CompositeProperty(
        prefix = "contract",
        delimiter = "_"
    )
    private Map<String, Object> contractMetadata;
}
```

If the `Map` has keys `signedYear` and `region`, the corresponding properties reside on the relationship as `contract_signedYear` and `contract_region`.

Cypher can query those properties directly:

```cypher
MATCH (customer:Customer)-[p:PARTNER_OF]->(company:Company)
WHERE p.contract_region = $region
RETURN customer, company, p.contract_signedYear
```

Thus, `@CompositeProperty` follows the same `prefix` and `delimiter` rules on both nodes and relationships. Choose prefixes based on the semantics of the component holding the `Map` so node properties are not confused with relationship properties.

## 10. When to Use a Composite Map vs. Dedicated Fields?

Not every group of attributes needs `@CompositeProperty`.

| Scenario | Suitable Modeling Approach |
| --- | --- |
| Key set varies per customer or data source | `Map` with `@CompositeProperty` |
| Fixed attribute with business meaning and frequent queries | Dedicated Java field, optionally with `@Property` |
| Need a prefix or delimiter matching an existing schema | `@CompositeProperty(prefix, delimiter)` |
| Custom Java object to decompose into multiple properties | Custom `Neo4jPersistentPropertyToMapConverter` |
| Multi-level nested data or independent lifecycle | Model as separate node/relationship or a structured converter |
| Need constraints, indexes, and strict per-field schema control | Dedicated field or stably named property |

An overly broad `Map` group can make the schema hard to understand and inspect. If keys form a stable set that appears in many business queries, consider promoting them to explicit fields. If keys are genuinely flexible and managed per source, composite properties reduce the number of Java fields while still storing each value as a queryable property.

## 11. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Assuming the `Map` is stored as a nested `Map` property | Cypher queries do not find the expected structure | Understand that each entry is flattened into its own property |
| Forgetting the default field-name prefix | Neo4j property names differ from expectations | Derive the prefix from the field name when unconfigured |
| Assuming the default delimiter is an underscore | Queries target wrong property names | Remember the default delimiter is a dot |
| Using the same prefix for multiple maps | Duplicate keys can overwrite one another | Use a distinct namespace per group |
| Changing prefix after data already exists | SDN reads using new property names and misses old properties | Plan a migration to rename properties before or alongside changing the mapping |
| Placing a nested `Map` directly as a value | Not supported by the default converter | Flatten the data or write a custom converter |
| Using an arbitrary object as a value | Cannot be converted to a Neo4j property | Use supported types or register a converter |
| Using a `Map` for core fields needing strict constraints | Hard to enforce schema and queries | Declare explicit fields once the structure stabilizes |

## 12. Self-Check Questions

1. How does `@CompositeProperty` differ from storing a `Map` as JSON?
2. If a field named `contact` declares no `prefix` or `delimiter`, what property is the key `city` mapped to?
3. What property name do `prefix = "profile"` and `delimiter = "_"` produce for the key `language`?
4. Why should two maps not share the same prefix if they can contain identical keys?
5. Can `@CompositeProperty` be placed on a field of `@RelationshipProperties`?
6. Why are nested maps not supported directly by the default converter?
7. When should a key in a `Map` be promoted to a dedicated Java field?
8. How do you query a composite property with Cypher?

## Conclusion

`@CompositeProperty` lets SDN flatten `Map` entries into individual properties on a node or relationship. `prefix` provides a namespace for the property group, while `delimiter` defines how the prefix joins with the key. When unconfigured, the prefix defaults to the field name and the delimiter defaults to a dot.

For stable mapping, design unique prefixes, follow clear key conventions, avoid ambiguous delimiters, and do not use nested maps with the default converter. Use composite properties for extensible data with flexible keys; keep core attributes as dedicated fields when you need tight control over schemas, indexes, constraints, and queries.
