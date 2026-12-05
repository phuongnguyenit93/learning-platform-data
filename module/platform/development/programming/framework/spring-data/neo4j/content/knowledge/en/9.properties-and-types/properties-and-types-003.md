# Non-Existent Properties, Null Values, and Java Primitives

When mapping data between Neo4j and Java, a field may not have a property on the node, may be read as `null`, or may hold a default value like `0` or `false`. These states directly affect Cypher query results and how Spring Data Neo4j (SDN) maps entities.

Neo4j does not store properties with a `null` value: assigning `null` to a property deletes that property from the node or relationship. Therefore, in the stored graph, "non-existent property" and "property with a null value" are not two separate data states. When read into Java, a reference type like `Integer` can represent the missing-value state using `null`, whereas a primitive type like `int` always holds a numeric value and cannot represent that state.

This lesson explains property semantics in Neo4j, how to check for null values in Cypher, differences between Java primitives and wrappers, and how to design entities and update flows so missing data is not accidentally turned into default values.

## 1. Properties in Neo4j Can Exist or Not Exist

Neo4j stores attributes on nodes and relationships as name–value pairs. For example, a `Person` node may contain `name`, `age`, and `email`:

```cypher
CREATE (p:Person {
    personId: 'P-100',
    name: 'An',
    age: 28,
    email: 'an@example.com'
});
```

Another node might not have `email` yet:

```cypher
CREATE (p:Person {
    personId: 'P-101',
    name: 'Binh',
    age: 31
});
```

In the second node, the `email` property does not exist. Neo4j does not store an `email = null` pair to represent this state. If a Cypher expression reads `p.email`, the result is `null` because the property is not found.

Some common operations:

| Operation | State After Operation |
|---|---|
| `SET p.age = 28` | Property `age` exists and has value `28` |
| `SET p.age = 0` | Property `age` exists and has value `0` |
| `SET p.age = null` | Property `age` is deleted |
| `REMOVE p.age` | Property `age` is deleted |
| Reading `p.age` when the property does not exist | Expression returns `null` |

Important point: `0`, `false`, and the empty string `''` are real storable values. They differ from a non-existent property. Do not use these values as substitutes for `null` unless that is genuinely a business rule.

## 2. Reading and Filtering Null Properties with Cypher

In Cypher, use `IS NULL` and `IS NOT NULL` to check properties:

```cypher
// Find people without an email.
MATCH (p:Person)
WHERE p.email IS NULL
RETURN p.personId, p.name;

// Find people who have an email.
MATCH (p:Person)
WHERE p.email IS NOT NULL
RETURN p.personId, p.email;
```

Do not write `p.email = null` to check for missing values:

```cypher
// Do not use this comparison to find missing properties.
MATCH (p:Person)
WHERE p.email = null
RETURN p;
```

In Cypher's three-valued logic, a comparison with `null` evaluates to `null`, not `true` or `false`. The `WHERE` clause only keeps rows where the condition evaluates to `true`, so the query above returns no nodes missing an email. Using `IS NULL` is the correct approach.

To see which properties are actually present, you can inspect the node's property map:

```cypher
MATCH (p:Person)
RETURN p.personId AS personId,
       p.email AS emailValue,
       'email' IN keys(p) AS hasEmailProperty,
       properties(p) AS storedProperties;
```

`keys(p)` returns the names of properties currently stored on the node; `properties(p)` returns a map of the existing properties. For stored node properties, `p.email IS NULL` corresponds to the property having no value, while `'email' IN keys(p)` indicates whether the key is present.

## 3. Setting Null Deletes the Property

Suppose a person changes their email address and the application wants to delete the old email. You can use:

```cypher
MATCH (p:Person {personId: 'P-100'})
SET p.email = null
RETURN p.personId, p.email;
```

After this statement, the `email` property no longer exists. An explicit equivalent is:

```cypher
MATCH (p:Person {personId: 'P-100'})
REMOVE p.email
RETURN p.personId, p.email;
```

`SET property = null` is useful when a parameter coming from the application can be null. For example, a repository query receiving an `email` parameter:

```java
public interface PersonEmailView {
    String getPersonId();
    String getEmail();
}
```

Add the following method to the corresponding repository:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Person {personId: $personId})
    SET p.email = $email
    RETURN p.personId AS personId,
           p.email AS email
    """)
PersonEmailView updateEmail(
    @Param("personId") String personId,
    @Param("email") String email
);
```

When the `$email` parameter is `null`, Neo4j deletes the `email` property. If business logic requires keeping the existing email when the client omits that field, the service must distinguish "field not sent" from "field sent with value null" before calling the query. You cannot infer these two intents solely from the `String` value once the framework has bound both to `null`.

## 4. Java Primitives Cannot Represent Null

Java has two common data type categories when mapping properties:

- **Primitive:** `int`, `long`, `double`, `boolean`, and other primitive types. A primitive variable always holds a value; it cannot hold `null`.
- **Wrapper/reference:** `Integer`, `Long`, `Double`, `Boolean`, `String`, and object types. Variables can hold `null`.

The default value of a primitive when a field has not been assigned is:

| Type | Default Value |
|---|---:|
| `byte`, `short`, `int`, `long` | `0` |
| `float`, `double` | `0.0` |
| `char` | `\u0000` character |
| `boolean` | `false` |

Example:

```java
public class PersonFlags {
    private int age;
    private boolean verified;

    private Integer score;
    private Boolean marketingOptIn;
}
```

If the fields above are created by the default constructor and remain unassigned, `age` is `0`, `verified` is `false`, while `score` and `marketingOptIn` are `null`. Primitives lack a third state to represent "unknown" or "not provided".

Therefore, if `0` is a valid age or `false` is a meaningful choice, using a primitive can lose information: the application cannot tell whether `0`/`false` came from stored data or is merely Java's default value. For properties that may be missing, wrappers are usually more appropriate.

## 5. Mapping Optional Properties in Spring Data Neo4j

In SDN, an entity is the Java model of a node. For a property that may not exist, use the corresponding reference type:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.GeneratedValue;

@Node("Person")
public class Person {
    @Id
    @GeneratedValue
    private Long id;

    private String personId;
    private String name;

    // May not be stored on the node yet.
    private Integer age;
    private Boolean verified;
    private String email;

    protected Person() {
    }

    public Integer getAge() {
        return age;
    }

    public Boolean getVerified() {
        return verified;
    }

    public String getEmail() {
        return email;
    }
}
```

When a node lacks the `age`, `verified`, or `email` property, the corresponding reference fields can be represented as `null` in the mapped entity. This helps the service distinguish missing data from stored `0` or `false` values.

If a property is required and the application always assigns a value upon node creation, a primitive can be an appropriate choice:

```java
@Node("Account")
public class Account {
    @Id
    @GeneratedValue
    private Long id;

    private String accountNumber;

    // Domain rules require these two properties to always have values.
    private int loginCount;
    private boolean enabled;

    protected Account() {
    }
}
```

For `loginCount` and `enabled`, set initial business values when creating an account, such as `0` and `true` or `false` according to policy. Do not rely on JVM defaults as a substitute for business initialization. If legacy data might be missing these properties, perform a migration/backfill before switching the entity to primitives.

Note: `@Id` and `@GeneratedValue` in the examples only illustrate node identity. Other getters, setters, and constructors are omitted. When using constructor mapping or records, ensure the constructor also handles missing properties properly; the "primitives cannot accept null" rule still applies.

## 6. Avoiding Turning Missing Data into Default Values

A common mistake is using primitives for optional data and then interpreting the default value as real data. For example:

```java
public class Profile {
    private int age;
}
```

If `age` is not stored on the node, a newly created `int` field has the value `0`. When the service returns `age = 0`, the client might mistakenly assume the user's age is actually 0.

Fix the model to:

```java
public class Profile {
    private Integer age;
}
```

Now, `null` can represent unavailable data; `0` remains a specific numeric value. At the API layer, decide how `null` should be represented in JSON according to the application's contract.

Do not replace every `null` with `0`, `false`, or `""` just to avoid null checks. Only use a default value when it has clear business meaning. If you need a default value when reading, you can use `coalesce` in Cypher:

```cypher
MATCH (p:Person)
RETURN p.personId AS personId,
       p.age AS storedAge,
       coalesce(p.age, 18) AS ageForDisplay;
```

`coalesce` only produces a fallback value in the query result; it does not write `18` back to the node. Thus, stored data preserves its missing state. Only use this fallback if `18` is genuinely an appropriate value for the current display or calculation purpose.

## 7. Distinguishing Field Omission from Field Deletion Requests

In PATCH-style update APIs, there are three common intents:

1. Client omits `email`: keep the current email.
2. Client sends `email: null`: delete the current email.
3. Client sends `email: "new@example.com"`: update to the new email.

If the DTO only has `String email`, after deserialization both omitting the field and sending `null` may become `null`. The service then lacks enough information to distinguish the two intents.

A DTO can track presence state separately:

```java
public class UpdatePersonRequest {
    private boolean emailProvided;
    private String email;

    public boolean isEmailProvided() {
        return emailProvided;
    }

    public String getEmail() {
        return email;
    }
}
```

The application must configure deserialization or setters so that `emailProvided` becomes `true` only when the `email` key appears in JSON, even if the key's value is `null`. Another option is using a tri-state type such as `JsonNullable<T>` from an appropriate library. Only use `Optional<String>` for a DTO field if the framework and API contract explicitly define how to distinguish missing from explicit null; plain `Optional` usually does not solve both states on its own.

The service can handle it by state:

```java
if (request.isEmailProvided()) {
    // null email: delete the property in Neo4j.
    // non-null email: write the new value.
    personRepository.updateEmail(personId, request.getEmail());
}
// emailProvided=false: do not update the property.
```

This rule prevents accidental data deletion when a client only updates another field, such as display name.

## 8. Modeling Business States When More Than Null Is Needed

In Neo4j, a missing property and a property assigned null cannot be stored as two distinct states. If business logic needs to distinguish "unverified", "not applicable", and "verified with value", model that status as a separate property.

Birth date profile example:

```cypher
CREATE (p:Person {
    personId: 'P-200',
    birthDateStatus: 'UNKNOWN'
});
```

When the user provides a birth date:

```cypher
MATCH (p:Person {personId: 'P-200'})
SET p.birthDate = date('1995-04-12'),
    p.birthDateStatus = 'KNOWN';
```

When the information is determined to be not applicable:

```cypher
MATCH (p:Person {personId: 'P-200'})
REMOVE p.birthDate
SET p.birthDateStatus = 'NOT_APPLICABLE';
```

Here, `birthDateStatus` stores the business state; `birthDate` only exists when there is a specific date. The application can use a Java enum to restrict valid values:

```java
public enum BirthDateStatus {
    UNKNOWN,
    KNOWN,
    NOT_APPLICABLE
}
```

Do not use a sentinel date like `1900-01-01` or `-1` to represent missing data. Sentinel values can be mistaken for real data in queries, reports, or integrations.

## 9. Checking Missing Properties in Query Tools

Neo4j Browser and Cypher Shell can verify property states directly. For example, finding Person nodes without an age:

```cypher
MATCH (p:Person)
WHERE p.age IS NULL
RETURN p.personId AS personId,
       p.name AS name,
       'age' IN keys(p) AS hasAge;
```

Finding nodes with an age:

```cypher
MATCH (p:Person)
WHERE p.age IS NOT NULL
RETURN p.personId, p.age
ORDER BY p.age;
```

Setting an age value for a person:

```cypher
MATCH (p:Person {personId: 'P-100'})
SET p.age = 29
RETURN p.personId, p.age;
```

Deleting age:

```cypher
MATCH (p:Person {personId: 'P-100'})
SET p.age = null
RETURN p.personId, p.age,
       'age' IN keys(p) AS hasAge;
```

After the delete operation, `p.age` returns `null` and `hasAge` is `false`. If replaced with `SET p.age = 0`, `hasAge` will be `true` and the returned value will be `0`.

## 10. Rules for Choosing Java Types

| Data Requirement | Recommended Java Type | Reason |
|---|---|---|
| Age that may be unknown | `Integer` | Can represent `null` and `0` |
| Verification flag that may be unset | `Boolean` | Distinguishes `null`, `true`, and `false` |
| Counter always having a value and explicitly initialized | `long` or `int` | Value always exists per domain rules |
| Required toggle status | `boolean` | Appropriate when the application always defines true/false |
| Optional email | `String` | Can represent `null`; empty string remains a distinct value |
| Optional date | `LocalDate` | Can represent `null` when no date is present |

Some practical principles:

1. Use wrappers for properties that may be missing or unknown.
2. Use primitives for required properties that always have a value and are explicitly initialized.
3. Do not rely on JVM default values to replace business rules.
4. Use `IS NULL`/`IS NOT NULL` in Cypher instead of comparing with `= null`.
5. Remember that `SET property = null` deletes the property from the graph.
6. For PATCH operations, store field presence state to distinguish skipping an update from a deletion request.
7. When multiple business states are needed, model them with an enum or a dedicated status property.

## 11. Self-Check

1. How does Neo4j store a property with a `null` value?
2. What is the difference between `SET p.age = 0` and `SET p.age = null`?
3. Why is `WHERE p.email = null` not the right way to find nodes without an email?
4. When the `age` property does not exist, what misunderstanding can a Java field of type `int` cause?
5. When should you use `Integer` instead of `int` in an SDN entity?
6. In a PATCH API, how do you distinguish a client omitting `email` from a client sending `email: null`?
7. If you need to distinguish `UNKNOWN` and `NOT_APPLICABLE`, why should you store a dedicated status property?
