# Matching All or Any Selected Properties

When building search screens, users typically enter only a few criteria. Some filter by name and city, while others enter only an email or status. Writing a separate repository method for each combination quickly causes the number of methods to grow and becomes difficult to maintain.

**Query by Example (QBE)** solves this problem by taking a sample object as the search criterion. The application fills in the properties to search for on that object, creates an **Example**, and hands it to the repository to execute. **ExampleMatcher** decides whether criteria are combined with AND or OR logic, how strings are matched, how null values are handled, and which properties to ignore.

In Spring Data Neo4j (SDN), **Neo4jRepository** already integrates **QueryByExampleExecutor**. You can use QBE directly on the repository to find nodes by entity properties without manually writing Cypher for simple conditions.

After this lesson, you will be able to:

- Create a **Probe**, **ExampleMatcher**, and **Example** for dynamic searching.
- Distinguish between **matching()** (match all) and **matchingAny()** (match any).
- Select which properties participate in the condition using probe values, **withIgnorePaths**, and null handling.
- Customize string matching and case-insensitive matching.
- Use QBE methods and the fluent API to sort, paginate, limit, or project results.
- Recognize when QBE lacks expressiveness and when to switch to derived queries or Cypher.

## 1. What Are the Components of QBE?

QBE has four components:

| Component | Role |
|---|---|
| **Probe** | The domain object containing the values to use as criteria |
| **ExampleMatcher** | Configures how criteria are combined, string matching, ignored properties, and null handling |
| **Example** | Packages the probe together with the matcher into a query condition |
| **FetchableFluentQuery** | An API to customize Example execution, such as sorting, pagination, projection, and result retrieval |

For example, if a probe has name **An** and city **Ho Chi Minh City**, the default matcher requires both name and city to match. There is no need to create a repository method whose name includes both properties.

## 2. Preparing the Entity and Repository

Suppose an application manages user profiles:

~~~java
package com.acme.graph.domain;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private String email;
    private String city;
    private String status;

    public Person() {
    }

    public Person(String name, String email, String city, String status) {
        this.name = name;
        this.email = email;
        this.city = city;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }

    public String getCity() {
        return city;
    }

    public String getStatus() {
        return status;
    }

    public void setName(String name) {
        this.name = name;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

Declare the repository:

~~~java
package com.acme.graph.repository;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import com.acme.graph.domain.Person;

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {
}
~~~

**Neo4jRepository<Person, Long>** already provides QBE methods such as **findAll(Example)**, **findOne(Example)**, **count(Example)**, **exists(Example)**, and **findBy(Example, queryFunction)**. There is no need to additionally extend **QueryByExampleExecutor<Person>** because that interface is already a superinterface of **Neo4jRepository**.

## 3. Creating a Simple Example

First, create a probe and populate only the properties you want to search by:

~~~java
import java.util.List;

import org.springframework.data.domain.Example;

import com.acme.graph.domain.Person;
import com.acme.graph.repository.PersonRepository;

Person probe = new Person();
probe.setName("An");
probe.setCity("Ho Chi Minh City");

Example<Person> example = Example.of(probe);

List<Person> people = personRepository.findAll(example);
~~~

The example assumes the entity has corresponding setters for the populated properties. When executing the query, QBE only includes properties with non-null values in the condition by default. The **email**, **status**, and **id** properties are null, so they do not participate in the condition.

You can visualize the generated condition as follows:

~~~cypher
MATCH (p:Person)
WHERE p.name = $name
  AND p.city = $city
RETURN p
~~~

This is a logical representation to understand QBE; SDN automatically generates the actual query based on entity metadata and the probe, without requiring you to write the Cypher statement above.

**Example** is an immutable object. If you want to change the conditions, create a new probe or Example instead of trying to modify an already-created Example.

## 4. Matching All Properties with matching()

**ExampleMatcher.matching()** configures the mode that matches all selected criteria. This is also the default mode when calling **Example.of(probe)** without passing a matcher.

For example, finding people with name **An**, city **Ho Chi Minh City**, and status **ACTIVE**:

~~~java
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

import com.acme.graph.domain.Person;

Person probe = new Person();
probe.setName("An");
probe.setCity("Ho Chi Minh City");
probe.setStatus("ACTIVE");

ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "email");

Example<Person> example = Example.of(probe, matcher);

List<Person> results = personRepository.findAll(example);
~~~

Equivalent logic:

~~~text
name = "An"
AND city = "Ho Chi Minh City"
AND status = "ACTIVE"
~~~

A node is only returned when it satisfies all selected conditions. **withIgnorePaths** removes properties from the criteria even when the probe has values in those properties. In the example, ID and email do not participate in the query.

Use matching when the criteria are mandatory conditions that must all hold true together, such as filtering profiles by city, status, and account type.

## 5. Matching Any Property with matchingAny()

If the search requirement allows any one of multiple criteria to match, use **ExampleMatcher.matchingAny()**.

For example, the user can enter either a name or an email to search for profiles:

~~~java
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

import com.acme.graph.domain.Person;

Person probe = new Person();
probe.setName("an");
probe.setEmail("an@example.com");

ExampleMatcher matcher = ExampleMatcher.matchingAny()
    .withIgnorePaths("id", "city", "status");

Example<Person> example = Example.of(probe, matcher);

List<Person> results = personRepository.findAll(example);
~~~

Equivalent logic:

~~~text
name = "an"
OR email = "an@example.com"
~~~

As long as either condition is true, the profile can be returned. Null properties or explicitly ignored properties do not add extra OR conditions.

### Comparing the Two Modes

Suppose the probe contains:

- **name = "An"**
- **city = "Da Nang"**
- **status = "ACTIVE"**

| Node data | matching() | matchingAny() |
|---|---|---|
| An, Da Nang, ACTIVE | Match | Match |
| An, Hanoi, ACTIVE | No match | Match |
| Binh, Da Nang, INACTIVE | No match | Match |
| Binh, Hanoi, ACTIVE | No match | Match |
| Binh, Hanoi, INACTIVE | No match | No match |

Choose the mode based on business semantics. **matchingAny()** can return more results because only one criterion needs to be satisfied.

## 6. Selecting Properties to Participate in Conditions

QBE decides which properties are included in the query based on probe values and matcher configuration.

### Ignoring Null by Default

Null values in the probe are ignored by default:

~~~java
Person probe = new Person();
probe.setName("An");
probe.setCity(null);
probe.setEmail(null);

Example<Person> example = Example.of(probe);
~~~

Only **name** participates in the condition. The city and email properties are not required to be null.

This is an important point when building optional filters: leaving a property unset means not filtering by that property.

### Ignoring Specific Properties

Even when the probe already has a value, you can exclude a property from the condition:

~~~java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIgnorePaths("id", "status");
~~~

This is useful for IDs, administrative fields, versions, or properties populated automatically that are not part of the search criteria.

### Including Null Values

If you want to check for properties without a value, you can use **withIncludeNullValues()**:

~~~java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withIncludeNullValues()
    .withIgnorePaths("id");
~~~

Null properties can then participate in the criteria. In Neo4j, a property with a null value is not stored as a separate value; assigning null is equivalent to removing the property. Checking for null therefore relates to properties that do not exist on the node. Use this mode intentionally, as it can turn many unset properties into filter conditions.

### Watch Out for Primitive Types

QBE determines whether a property participates in the condition based on nullability. Primitive types like **int**, **long**, and **boolean** always have default values, so they may participate in the condition even if the application did not intend to filter on them.

For example, a probe with an unset **boolean active** field will have the value **false**. QBE may interpret that as a criterion to find inactive people. For optional filter fields, prefer wrapper types like **Boolean**, **Integer**, or **Long**, or proactively add the property to **withIgnorePaths**.

## 7. Customizing String Matching

By default, strings are matched exactly and case-sensitively. **ExampleMatcher** allows you to change the matching behavior.

Common modes:

| StringMatcher | Meaning | Probe example |
|---|---|---|
| **EXACT** | Matches the entire string | An |
| **STARTING** | String starts with the probe value | An |
| **ENDING** | String ends with the probe value | An |
| **CONTAINING** | String contains the probe value | An |
| **REGEX** | Matches a regular expression | ^An.* |

Example finding people whose name contains **an**, case-insensitively:

~~~java
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

import com.acme.graph.domain.Person;

Person probe = new Person();
probe.setName("an");

ExampleMatcher matcher = ExampleMatcher.matching()
    .withMatcher(
        "name",
        match -> match.contains().ignoreCase()
    )
    .withIgnorePaths("id", "email", "city", "status");

Example<Person> example = Example.of(probe, matcher);

List<Person> results = personRepository.findAll(example);
~~~

You can configure multiple properties with different rules:

~~~java
ExampleMatcher matcher = ExampleMatcher.matching()
    .withMatcher("name", match -> match.contains().ignoreCase())
    .withMatcher("email", match -> match.exact().ignoreCase())
    .withIgnorePaths("id", "city", "status");
~~~

Rules configured at the property level override the matcher default. Support for string matching modes depends on the store; SDN supports modes such as starts, contains, ends, and regex. For non-string properties, QBE uses exact comparison.

## 8. Using the Fluent API for Sorting and Pagination

In addition to **findAll(example)**, the repository supports a fluent API via **findBy(example, queryFunction)**. This API lets you control results without modifying the Example.

Example paginating and sorting by name:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Person> page = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("name").ascending())
        .page(PageRequest.of(0, 20))
);
~~~

Some commonly used fluent operations:

| Operation | Purpose |
|---|---|
| **sortBy(Sort)** | Sort results |
| **limit(n)** | Limit the number of results |
| **as(Class)** | Select the returned projection type |
| **project(String...)** | Fetch only the required properties |
| **first()** | Return the first result as an Optional |
| **one()** | Require at most one result |
| **all()** | Fetch all results |
| **page(Pageable)** | Return a Page |
| **slice(Pageable)** | Return a Slice |
| **count()** | Count matching results |
| **exists()** | Check whether any result exists |

Example fetching only the first person in name order:

~~~java
import java.util.Optional;

import org.springframework.data.domain.Sort;

Optional<Person> firstMatch = personRepository.findBy(
    example,
    query -> query
        .sortBy(Sort.by("name").ascending())
        .first()
);
~~~

**one()** throws an error if more than one result exists. Use it when business logic requires a unique result and the search criteria are designed to guarantee that.

If you use **stream()**, close the stream after processing because a stream holds result-reading resources:

~~~java
import java.util.stream.Stream;

try (Stream<Person> people = personRepository.findBy(
        example,
        query -> query.stream())) {
    people.forEach(person -> {
        // Process each profile here.
    });
}
~~~

## 9. Limitations of Query by Example in Neo4j

QBE is well suited for dynamic filters on simple entity properties. However, it does not replace all querying capabilities of Cypher.

**Cannot express arbitrary grouped logic conditions.** QBE has AND or OR modes for selected criteria, but cannot express complex grouped expressions such as:

~~~text
name = "An"
OR
(city = "Da Nang" AND status = "ACTIVE")
~~~

**Does not replace graph traversal queries.** If you need to find a Person who has a relationship to a Movie satisfying certain conditions—such as someone who acted in a movie with a specific release year—use a derived query supporting property traversal, **@Query**, or the appropriate Cypher DSL.

**Property paths do not equate to nested condition groups.** ExampleMatcher allows optional configuration for property paths such as **address.city** when the mapping and store support that path. This does not mean QBE supports all kinds of nested condition groups or arbitrary relationship traversals in Neo4j.

**Non-string types use exact matching.** QBE is not a general-purpose range query or arithmetic expression language. If you need date ranges, greater-than/less-than conditions, multiple parenthesized OR/AND branches, or complex relationship queries, choose a derived query or Cypher.

## 10. Common Errors

**Probe with no criteria.** If all properties are null or ignored, the query may have no filter conditions left and return a very large dataset. Validate at least one criterion before calling the repository.

**Using matchingAny when business logic requires all.** A result matching only a single property may be returned. Clarify the AND/OR intent before creating the matcher.

**Forgetting to ignore ID.** If the probe accidentally contains an ID, QBE may restrict results to that exact identifier. Use **withIgnorePaths("id")** when ID is not a search criterion.

**Using primitives for optional filters.** Default values 0 or false can become criteria. Use wrappers or ignore the property.

**Assuming null means no filter in every mode.** By default null is ignored, but **withIncludeNullValues()** changes this behavior.

**Expecting strings to always be case-insensitive.** Explicitly configure **ignoreCase()** if the business requirement calls for it.

**Using QBE for complex graph queries.** When conditions require traversal, multiple logic groups, or custom calculations, switch to Cypher or an appropriate query tool.

## 11. Self-Check

1. What roles do Probe, ExampleMatcher, and Example play in QBE?
2. How do **matching()** and **matchingAny()** differ?
3. Why are null properties ignored by default?
4. What does **withIgnorePaths** do?
5. Why can primitive types create unintended conditions?
6. When should you use **withIncludeNullValues()**?
7. Why is QBE unsuitable for a traversal query with multiple AND/OR condition groups?

**Practice exercise:** Build a Person search feature with fields name, email, city, and status. Create one example using **matching()** to require name, city, and status to all match. Create a second example using **matchingAny()** to search by name or email. Add a case-insensitive contains rule for name, ignore ID, and paginate results by name. Finally, test a probe with no criteria and a probe with a default primitive field to observe why input validation is necessary.

## References

- [Spring Data Neo4j — Query by Example](https://docs.spring.io/spring-data/neo4j/reference/query-by-example.html)
- [Spring Data Neo4j API — Neo4jRepository](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/repository/Neo4jRepository.html)
- [Spring Data Commons — Query by Example](https://docs.spring.io/spring-data/commons/reference/query-by-example.html)
- [Spring Data Neo4j — FAQ: Find by example](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
