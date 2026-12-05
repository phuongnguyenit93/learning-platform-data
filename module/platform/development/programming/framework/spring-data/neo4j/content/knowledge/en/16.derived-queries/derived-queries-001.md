# Method Name Structure and Query Lookup Strategy

Spring Data Neo4j (SDN) lets you declare queries directly in repository method names. This mechanism is commonly called a derived query or query derivation: Spring Data parses the method name, resolves the properties in the entity model, and generates the corresponding Cypher query. For common filtering, sorting, and counting operations, derived queries keep repositories concise and express the query intent right in the method signature.

To use them effectively, you need to understand the method name structure, condition keywords, how the parser traverses property paths, and how Spring Data decides whether to use a derived query or a declared query. A method name is part of a technical contract: even a misspelled property name or a misplaced keyword can prevent the repository from initializing or produce a query different from what you intended.

## How do derived queries work?

Suppose an application manages employees and departments. The Java entities have simple properties and a relationship to **Department**:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Department")
public class Department {

    @Id
    private String code;

    private String name;

    protected Department() {
    }
}
~~~

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String firstName;
    private String lastName;
    private String email;
    private String status;
    private Integer age;
    private Boolean active;

    @Relationship(type = "WORKS_IN")
    private Department department;

    protected Person() {
    }
}
~~~

The repository declares query methods using Java property names:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    List<Person> findByLastName(String lastName);

    List<Person> findByLastNameAndActiveTrue(String lastName);

    List<Person> findByAgeGreaterThanEqual(Integer minimumAge);
}
~~~

When Spring creates the repository proxy, the framework parses the name of each method that does not have a declared query. For example, **findByLastNameAndActiveTrue** is split into:

- **find**: the read operation kind.
- **By**: the start of the condition clause.
- **LastName**: the **lastName** property.
- **And**: connects conditions.
- **ActiveTrue**: the **active** property must have the value true.

SDN uses the entity metadata to generate Cypher and map the results to the return type. Developers do not have to write **MATCH** or **WHERE** for these simple conditions.

## Method name structure

A typical derived query name can be read according to the following structure:

~~~text
find [Distinct] [TopN | FirstN] By <PropertyPath> <Operator>
    [And | Or <PropertyPath> <Operator>]
    [OrderBy <PropertyPath> [Asc | Desc]]
~~~

Each part has the following meaning:

| Name part | Role | Example |
|---|---|---|
| Subject/prefix | Chooses the operation kind | **find**, **exists**, **count**, **delete** |
| **Distinct** | Requests non-duplicate results | **findDistinctByLastName** |
| **Top** or **First** | Limits the number of results | **findTop10ByActiveTrue** |
| **By** | Separates the subject and predicate | **findByEmail** |
| Property path | Identifies the property to check | **LastName**, **DepartmentName** |
| Operator | Specifies the comparison | **Containing**, **GreaterThan** |
| **And**, **Or** | Combines multiple conditions | **findByLastNameAndActiveTrue** |
| **OrderBy** | Sorts the results | **findByActiveTrueOrderByLastNameAsc** |

Property names follow Java camel case. **lastName** becomes **LastName**, and **employeeCode** becomes **EmployeeCode**. Do not use the Neo4j label (**Person**) or the relationship name (**WORKS_IN**) in place of the property path.

Example:

~~~java
List<Person> findByLastNameAndAgeGreaterThanEqual(String lastName, Integer age);
~~~

This method finds people whose **lastName** equals the first parameter value and whose **age** is greater than or equal to the second parameter. The parameter order must match the order of conditions in the method name.

## Prefixes and operation kinds

Common prefixes define the goal of a method:

| Prefix | Purpose | Example |
|---|---|---|
| **find…By** | Reads matching entities or projections | **findByEmail** |
| **read…By**, **get…By**, **query…By** | Naming variants for read operations | **readByActiveTrue** |
| **exists…By** | Checks whether a matching record exists | **existsByEmail** |
| **count…By** | Counts matching entities | **countByActiveTrue** |
| **delete…By**, **remove…By** | Deletes matching entities | **deleteByEmployeeCode** |

Repository example:

~~~java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    boolean existsByEmail(String email);

    long countByActiveTrue();

    long deleteByEmployeeCode(String employeeCode);
}
~~~

Choose a return type that fits the intent: **boolean** for existence checks, **long** for counts, and **void** or a supported result type for delete operations. The behavior of deleting an entity that has relationships should be verified against your project's model and SDN version; deleting a node may involve relationships connected to that node. For high-impact operations, consider writing explicit Cypher to control exactly which nodes and edges are deleted.

## Predicates and common operators

The predicate starts after **By**. Spring Data Commons defines many query keywords; SDN translates supported expressions into Cypher. The table below describes commonly used operators. Verify the supported list against the SDN version you use, especially when queries involve complex data types or relationship structures.

| Keyword | Meaning | Example |
|---|---|---|
| No operator | Equality comparison | **findByLastName(value)** |
| **Is**, **Equals** | Explicit equality comparison | **findByEmailIs(value)** |
| **Not** | Not equal to value | **findByStatusNot(status)** |
| **GreaterThan**, **After** | Greater than | **findByAgeGreaterThan(age)** |
| **GreaterThanEqual** | Greater than or equal to | **findByAgeGreaterThanEqual(age)** |
| **LessThan**, **Before** | Less than | **findByAgeLessThan(age)** |
| **LessThanEqual** | Less than or equal to | **findByAgeLessThanEqual(age)** |
| **Between** | Within a range | **findByAgeBetween(min, max)** |
| **In**, **NotIn** | In or not in a set of values | **findByStatusIn(statuses)** |
| **IsNull**, **IsNotNull** | Property has no value or has a value | **findByEmailIsNotNull()** |
| **True**, **False** | Boolean true or false | **findByActiveTrue()** |
| **Containing** | String contains a substring | **findByLastNameContaining(fragment)** |
| **StartingWith**, **EndingWith** | String starts/ends with a value | **findByEmailStartingWith(prefix)** |
| **Like**, **NotLike** | Pattern matching | **findByLastNameLike(pattern)** |
| **IgnoreCase** | Case-insensitive string comparison | **findByEmailIgnoreCase(email)** |

Example filtering by an age range and a set of statuses:

~~~java
import java.util.Collection;

List<Person> findByAgeBetween(Integer minimum, Integer maximum);

List<Person> findByStatusIn(Collection<String> statuses);
~~~

With **Between**, both endpoints are typically inclusive. When business logic requires a half-open interval such as **age >= min AND age < max**, express it explicitly with two conditions or use **@Query** if the method name becomes hard to read.

Keywords such as **Containing**, **Like**, and **IgnoreCase** are specific to strings. Do not use them on numeric or boolean properties. For specialized data types, collection properties, temporal types, or spatial types, confirm support in your SDN version before relying on derived queries.

### Combining And and Or

You can chain multiple conditions:

~~~java
List<Person> findByLastNameAndActiveTrue(String lastName);

List<Person> findByFirstNameOrLastName(String firstName, String lastName);
~~~

**And** requires both conditions to be true; **Or** allows either condition to be true. For expressions with multiple parenthesized groups or complex logic, a method name does not show the structure as clearly as a Cypher query. In those cases, use **@Query** to write **WHERE**, parentheses, and evaluation order explicitly.

Avoid creating overly long method names just to encode complex business expressions. Long names are hard to review, make parser errors harder to spot, and cause domain changes to ripple into many method renames.

## Limiting results and sorting

You can request a limited number of results using **Top** or **First**:

~~~java
List<Person> findTop10ByActiveTrueOrderByLastNameAsc();

Optional<Person> findFirstByEmailIgnoreCase(String email);
~~~

**Top10** limits the results to at most ten items. **First** is equivalent to limiting to the first item in query order. If you do not specify **OrderBy**, the returned order is not guaranteed; do not use **First** as if it always selects the newest or smallest record.

Sorting is described with **OrderBy** and property names:

~~~java
List<Person> findByActiveTrueOrderByLastNameAscFirstNameAsc();
~~~

The example above sorts by **lastName** ascending, then **firstName** ascending. You can use **Desc** to sort descending:

~~~java
List<Person> findByActiveTrueOrderByAgeDescLastNameAsc();
~~~

If business logic requires picking one result according to specific criteria, specify both the property and direction explicitly, such as **findTop1ByDepartmentNameOrderByLastNameAsc**. A stable ordering should include a secondary tie-breaker when multiple records share the same sort value.

## Property paths across relationships

Derived queries can express filtering on properties of related entities when SDN supports that property path. For example, **Person** has the **department** relationship, and **Department** has the **name** property. You can declare:

~~~java
List<Person> findByDepartmentName(String departmentName);
~~~

The name is parsed as the **department.name** path. When you need to disambiguate the boundary between two properties, use an underscore:

~~~java
List<Person> findByDepartment_Name(String departmentName);
~~~

The underscore indicates a property path separator, not a property name in Neo4j. Names must match the Java model: **department** is the relationship property in **Person**, and **name** is the property on **Department**.

Conceptually equivalent Cypher example:

~~~cypher
MATCH (p:Person)-[:WORKS_IN]->(d:Department)
WHERE d.name = $departmentName
RETURN p;
~~~

This illustrates the query traversal path, not a guarantee that SDN will generate this exact Cypher verbatim. Relationship direction, mapping, aliases, and library version can cause the generated statement to differ. Verify with integration tests when querying across relationships is an important part of business logic.

If a property path becomes ambiguous or branches into multiple paths, write **@Query** with an explicit Cypher pattern. This is especially useful when you need to filter across multiple relationship levels, check whether a branch exists, or combine conditions with complex logic.

## Return types and result cardinality

The return type should reflect the number of results expected by the business logic:

| Return type | Meaning |
|---|---|
| **Person** | Expects one result; missing or multiple results must be handled per the method contract |
| **Optional<Person>** | May find zero or one entity |
| **List<Person>** | May return multiple results |
| **Collection<Person>** | A multi-element result collection |
| **boolean** | Commonly used for **exists…By** |
| **long** | Commonly used for **count…By** or affected count if supported by delete methods |
| Projection/DTO | Returns only selected fields |

Example:

~~~java
Optional<Person> findByEmail(String email);

List<Person> findByLastName(String lastName);

boolean existsByEmployeeCode(String employeeCode);

long countByActiveTrue();
~~~

If a condition is not guaranteed to be unique, avoid returning a single entity directly. For example, many people can share the same last name, so **findByLastName** should return **List<Person>**. If **email** is guaranteed unique by a constraint, **Optional<Person>** better expresses the application's expectation.

The return type does not create a uniqueness constraint by itself. If a property must be unique, enforce that rule with a constraint in Neo4j and handle errors during concurrent writes.

## Reserved repository methods and the findById rule

**Neo4jRepository** inherits methods such as **findById**, **existsById**, and **deleteById**. These are reserved repository methods that operate on the property annotated with **@Id**, not necessarily query methods searching a property named **id**.

For example, an entity with **employeeCode** as its ID:

~~~java
@Node("Person")
public class Person {

    @Id
    private String employeeCode;

    private String email;
}
~~~

Then:

~~~java
Optional<Person> person = people.findById("EMP-1042");
~~~

**findById** looks up by the **employeeCode** property annotated with **@Id**. It does not mean looking up by any property named **id** or by another code.

If an entity has a business property named **id** that is not the **@Id** property, a method named **findById** may be interpreted as the reserved repository method. Use a descriptive token so the parser recognizes it as a property query method, such as **findPersonById(String id)**, and check the entity's actual ID property name.

## Query Lookup Strategy

When Spring Data initializes a repository, the framework must decide where to obtain queries from. This mechanism is configured with **QueryLookupStrategy**.

There are three main strategies:

| Strategy | How it works | When appropriate |
|---|---|---|
| **CREATE** | Always creates a query from the method name | You want repositories to primarily use derived queries |
| **USE_DECLARED_QUERY** | Requires methods to have a declared query; does not derive if missing | You want full control over all queries via **@Query** or explicit declarations |
| **CREATE_IF_NOT_FOUND** | Looks for a declared query first; if none exists, derives from the method name | You want to combine **@Query** for complex queries and derived queries for simple ones |

**CREATE_IF_NOT_FOUND** is the common default in Spring Data. Therefore, a method with **@Query** uses the declared query, while a method without a declaration has its name parsed if possible.

You can configure the strategy explicitly when enabling repositories:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.repository.query.QueryLookupStrategy;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    queryLookupStrategy = QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND
)
public class Neo4jRepositoryConfiguration {
}
~~~

Usually you do not need to add this configuration if the default already fits. Customize it only when your project has an explicit policy on query sources. With **USE_DECLARED_QUERY**, a method that only has the name **findByEmail** without a declared query will not be automatically derived and may prevent the repository from starting up.

### Combining derived queries with @Query

Derived queries fit short, clear conditions. When you need multi-hop traversals, specialized projections, aggregations, subqueries, or Cypher logic that is hard to express in a method name, declare **@Query**. Example repository with a declared query:

~~~java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)-[:WORKS_IN]->(d:Department)
        WHERE d.name = $departmentName
          AND p.active = true
        RETURN p
        ORDER BY p.lastName, p.firstName
        """)
    List<Person> findActivePeopleInDepartment(
        @Param("departmentName") String departmentName
    );
}
~~~

A declared query makes the graph pattern, conditions, and ordering explicit. Use bind parameters instead of concatenating input data into Cypher strings. Give the method a business-descriptive name even though the query is not derived from the name.

## Choosing between derived queries and @Query

| Need | Recommended choice | Reason |
|---|---|---|
| Find by a single property | Derived query | Short, readable, and minimal code |
| Combine a few simple conditions | Derived query | Name directly expresses the predicate |
| Check existence or count | **exists…By**, **count…By** | Return type matches the goal directly |
| Simple result limit and sorting | **Top**/**First** and **OrderBy** | No need to write custom Cypher |
| Query across a simple property path | Derived query if supported by SDN | Leverages entity metadata |
| Multiple relationship branches or complex conditions | **@Query** | Full control over pattern and logic |
| Aggregations, paths, subqueries, or specialized projections | **@Query** | Method name is not expressive enough |
| Need optimized Cypher or Neo4j-specific features | **@Query** or **Neo4jClient** | Explicit statement and parameters |

Do not convert every query into **@Query**: doing so loses the benefits of query derivation for simple cases. Conversely, do not cram a complex query into a long method name. Choose the representation that maintainers can understand and verify quickly.

## Common errors and troubleshooting

| Error | Cause | How to handle |
|---|---|---|
| **No property ... found** | Property name in the method does not exist on the entity | Check camel case and the Java property path |
| Repository fails to initialize | Parser does not understand the name or strategy requires a declared query | Review method name, **@Query** annotation, and query lookup strategy |
| **findById** queries by an unexpected key | It is a reserved method using the **@Id** property | Use a query name with a descriptive token to query the business property |
| **First** returns unstable results | No ordering declared | Add **OrderBy** with explicit criteria |
| Method name is too long and hard to read | Cramming too many conditions or logic branches | Switch to **@Query** |
| Property path across a relationship does not work | Wrong relationship property name, direction, or mapping | Check the entity and test with an explicit Cypher query |
| **Optional<T>** encounters multiple results | Condition is not unique | Use **List<T>** or create a constraint if the domain requires uniqueness |
| Using an operator incompatible with the data type | Predicate does not match the property type | Choose an operator matching the type and confirm SDN version support |
| Using derived delete without understanding graph impact | Node may still have relationships or specific delete rules | Verify semantics and use explicit Cypher when fine control is needed |

When a derived query does not behave as expected, check in this order: property names in the entity, the **By** boundary, operators, parameter types, return type, and lookup strategy. For queries across relationships, check both the mapping and edge direction. If it is still unclear, write an equivalent Cypher query to verify the graph logic before putting it back into the repository.

## Hands-on exercises

Using the **Person** and **Department** entities from the beginning of this lesson, declare a repository and try the following requirements:

1. Find a person by email, returning **Optional<Person>**.
2. Find all people by last name.
3. Find active people by last name using **And** and **True**.
4. Find people whose age is greater than or equal to a threshold.
5. Count the number of active people.
6. Retrieve at most ten active people, sorted by last name then first name.
7. Find people by department name via the **department.name** property path.
8. Write a **@Query** method to find active people belonging to a department with a given name.
9. Try configuring **CREATE_IF_NOT_FOUND**, then observe the difference when using **USE_DECLARED_QUERY** with a method that lacks **@Query**.
10. Add a business property named **id** that is not **@Id**, then test naming with a descriptive token to avoid colliding with the reserved **findById** method.

Once finished, you should be able to explain how the parser splits subject and predicate, why property names must match the entity, when to use property paths across relationships, and how **QueryLookupStrategy** chooses between declared and derived queries.

Derived queries provide a concise way to write repositories for queries with familiar structures. Understanding method names and query lookup strategies helps Spring Data Neo4j applications keep repositories readable, avoid confusion between IDs and regular properties, and switch to explicit Cypher at the right time when query requirements exceed what a method name can express.
