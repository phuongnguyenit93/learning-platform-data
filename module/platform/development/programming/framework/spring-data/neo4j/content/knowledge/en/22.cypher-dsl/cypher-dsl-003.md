# Building Optional Filters and Condition Groups

In real-world applications, a search screen often has many criteria that users can leave blank: name, status, age range, city, or creation date. Writing a separate Cypher query for every combination of criteria quickly increases query count and makes maintenance difficult. Cypher-DSL lets you build queries from typed components, add conditions when inputs have values, and combine them into `AND`/`OR` groups.

With Spring Data Neo4j (SDN), you can render a `Statement` from Cypher-DSL and execute it via `Neo4jClient`. A clean way to organize this is to separate three concerns: identifying valid filters, building the condition tree, and binding parameter values. The Cypher structure is generated from the DSL; user data is passed as parameters.

## 1. What Are Optional Filters?

Suppose an application searches for `Person` nodes using these criteria:

- Name contains a text substring if the user enters a name.
- Age is greater than or equal to `minAge` if a lower bound is provided.
- Age is less than or equal to `maxAge` if an upper bound is provided.
- `active` status if the user selects a status.
- City belongs to one of the selected cities.

Users may enter only a name, select only a status, combine multiple criteria, or select nothing at all. An optional filter should not accidentally generate a comparison against `null`. Instead, only add a condition when the corresponding criterion has a valid value.

For example, if the user enters a name and selects `active = true`, the intended condition is:

~~~cypher
MATCH (p:Person)
WHERE p.name CONTAINS $name
  AND p.active = $active
RETURN p;
~~~

If the user enters only a name, the `p.active = $active` condition does not appear in the query. This differs from binding `$active` to `null`, because comparing against `null` in Cypher does not behave like an omitted filter.

## 2. Creating Conditions with Cypher-DSL

Cypher-DSL represents patterns and conditions as Java objects. For example:

~~~java
import org.neo4j.cypherdsl.core.Condition;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;
import org.neo4j.cypherdsl.core.renderer.Renderer;

import static org.neo4j.cypherdsl.core.Cypher.match;
import static org.neo4j.cypherdsl.core.Cypher.node;
import static org.neo4j.cypherdsl.core.Cypher.parameter;

Node person = node("Person").named("p");

Condition nameCondition =
    person.property("name").contains(parameter("name"));

Statement statement = match(person)
    .where(nameCondition)
    .returning(person)
    .build();

String cypher = Renderer.getDefaultRenderer().render(statement);
~~~

In this example:

- `node("Person").named("p")` creates a node pattern with label `Person` and alias `p`.
- `person.property("name")` references the `name` property.
- `parameter("name")` creates the `$name` parameter instead of embedding the value directly in the query.
- `contains(...)` creates a substring matching condition.
- `where(...)` attaches the condition to the pattern; `returning(...)` specifies the returned data.
- `Renderer` converts `Statement` into a Cypher string for execution.

Cypher-DSL constructs the query structure as objects before rendering. Therefore, the application can add or omit an expression without manually concatenating Cypher strings.

## 3. Combining Conditions with `AND` and `OR`

A composite condition often consists of smaller groups. For example, a user wants to find active people located in Hanoi or Ho Chi Minh City:

~~~java
Condition cityGroup =
    person.property("city").isEqualTo(parameter("hanoi"))
        .or(person.property("city").isEqualTo(parameter("hcmc")));

Condition activeCondition =
    person.property("active").isEqualTo(parameter("active"));

Condition combined = cityGroup.and(activeCondition);
~~~

The logical meaning is:

~~~cypher
WHERE (p.city = $hanoi OR p.city = $hcmc)
  AND p.active = $active
~~~

The city group uses `OR` because matching any one choice is sufficient. The status condition combines with the city group using `AND` because both requirements must hold.

Build logical groups first before combining them with outer conditions. This clarifies intent and avoids mistakes from misreading operator precedence between `AND` and `OR`.

## 4. Helpers for Combining Condition Lists

When the number of filters varies per request, conditions can be collected into a `List<Condition>`. The following two helpers combine all conditions with `AND` or combine alternatives with `OR`, respectively:

~~~java
import java.util.List;

import org.neo4j.cypherdsl.core.Condition;

static Condition allOf(List<Condition> conditions) {
    if (conditions.isEmpty()) {
        throw new IllegalArgumentException("At least one condition is required");
    }

    Condition result = conditions.get(0);
    for (int i = 1; i < conditions.size(); i++) {
        result = result.and(conditions.get(i));
    }
    return result;
}

static Condition anyOf(List<Condition> conditions) {
    if (conditions.isEmpty()) {
        throw new IllegalArgumentException("At least one alternative is required");
    }

    Condition result = conditions.get(0);
    for (int i = 1; i < conditions.size(); i++) {
        result = result.or(conditions.get(i));
    }
    return result;
}
~~~

Do not call these helpers with an empty list. `allOf` should not silently return a dummy condition like `true`, and `anyOf` should not silently return `false` unless the application has clearly defined what having no alternatives means. The caller needs to decide whether to omit the condition group altogether or return an empty result set.

## 5. Building Queries with Optional Filters

The example below uses a record as the search input:

~~~java
import java.util.List;

public record PersonFilter(
    String nameContains,
    Integer minAge,
    Integer maxAge,
    Boolean active,
    List<String> cities
) {
}
~~~

The repository builds the condition list and corresponding parameter map:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.neo4j.cypherdsl.core.Condition;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;
import org.neo4j.cypherdsl.core.renderer.Renderer;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

import static org.neo4j.cypherdsl.core.Cypher.match;
import static org.neo4j.cypherdsl.core.Cypher.node;
import static org.neo4j.cypherdsl.core.Cypher.parameter;

@Repository
public class PersonSearchRepository {

    private final Neo4jClient neo4jClient;
    private final Renderer renderer = Renderer.getDefaultRenderer();

    public PersonSearchRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Collection<Map<String, Object>> search(PersonFilter filter) {
        Node person = node("Person").named("p");
        List<Condition> conditions = new ArrayList<>();
        Map<String, Object> parameters = new HashMap<>();

        if (filter.nameContains() != null && !filter.nameContains().isBlank()) {
            conditions.add(
                person.property("name").contains(parameter("name"))
            );
            parameters.put("name", filter.nameContains().trim());
        }

        if (filter.minAge() != null) {
            conditions.add(
                person.property("age").gte(parameter("minAge"))
            );
            parameters.put("minAge", filter.minAge());
        }

        if (filter.maxAge() != null) {
            conditions.add(
                person.property("age").lte(parameter("maxAge"))
            );
            parameters.put("maxAge", filter.maxAge());
        }

        if (filter.active() != null) {
            conditions.add(
                person.property("active").isEqualTo(parameter("active"))
            );
            parameters.put("active", filter.active());
        }

        if (filter.cities() != null && !filter.cities().isEmpty()) {
            List<Condition> cityAlternatives = new ArrayList<>();
            int index = 0;

            for (String city : filter.cities()) {
                if (city != null && !city.isBlank()) {
                    String parameterName = "city" + index++;
                    cityAlternatives.add(
                        person.property("city").isEqualTo(parameter(parameterName))
                    );
                    parameters.put(parameterName, city.trim());
                }
            }

            if (!cityAlternatives.isEmpty()) {
                conditions.add(anyOf(cityAlternatives));
            }
        }

        // No filters: this search use case chooses to return an empty list.
        if (conditions.isEmpty()) {
            return List.of();
        }

        Statement statement = match(person)
            .where(allOf(conditions))
            .returning(person)
            .build();

        String cypher = renderer.render(statement);
        return neo4jClient.query(cypher)
            .bindAll(parameters)
            .fetch()
            .all();
    }
}
~~~

This example illustrates building conditions and executing record results via `Neo4jClient`. In a real application, you can replace the `Collection<Map<String, Object>>` return type with a DTO or custom mapper to avoid leaking driver data types outside the repository layer.

The two helpers `allOf` and `anyOf` from the previous section need to be placed in the same `PersonSearchRepository` class, or in a utility class accessible from the repository. The code snippets are separated to clarify each responsibility.

The processing flow consists of:

1. Creating the node pattern and collections for conditions and parameters.
2. Checking each field of `PersonFilter`.
3. If a field has a value, adding a `Condition` and placing the value into the map under the exact parameter name.
4. Grouping cities into an `OR` group, then adding that group to the main condition list.
5. Using `allOf` to combine the groups with `AND`.
6. Rendering the `Statement` and binding the parameter map upon execution.

Parameter names are generated from constants or internal application conventions. Request values are placed only in the map; never use request content to construct parameter names or Cypher syntax fragments directly.

## 6. Nested Condition Groups

A filter can have multiple logical groups. For example: find active people aged 18 to 30 located in Hanoi or Da Nang:

~~~java
Condition ageGroup =
    person.property("age").gte(parameter("minAge"))
        .and(person.property("age").lte(parameter("maxAge")));

Condition cityGroup =
    person.property("city").isEqualTo(parameter("cityA"))
        .or(person.property("city").isEqualTo(parameter("cityB")));

Condition finalCondition =
    person.property("active").isEqualTo(parameter("active"))
        .and(ageGroup)
        .and(cityGroup);
~~~

Intended logic:

~~~cypher
WHERE p.active = $active
  AND (p.age >= $minAge AND p.age <= $maxAge)
  AND (p.city = $cityA OR p.city = $cityB)
~~~

Groups can be nested deeper, but you should name variables after their business meaning such as `ageGroup`, `locationGroup`, and `statusGroup`. A clearly named condition tree is much easier to read and test than a long `and(...).or(...).and(...)` expression.

## 7. Distinguishing Optional and Mandatory Condition Groups

Not every filter should be omitted when empty. Some conditions are security or data-scoping constraints, such as tenant ID, access permissions, or viewable record status. These conditions must always be added to the query.

For example:

~~~java
conditions.add(
    person.property("tenantId").isEqualTo(parameter("tenantId"))
);
parameters.put("tenantId", currentTenantId);
~~~

`tenantId` is obtained from the server-side authentication context, not from an arbitrary request value. Search criteria like name or city may be optional; data partitioning and access-control conditions must be applied consistently.

If an `OR` group is optional, add it only when there is at least one valid alternative. If there are no alternatives, decide whether to omit the group according to business rules. Do not create an empty group expecting the DSL to automatically treat it as unconstrained.

## 8. Handling Value Ranges and Invalid Inputs

For age ranges, if `minAge` exceeds `maxAge`, the filter is invalid. Validate before building Cypher:

~~~java
if (filter.minAge() != null
        && filter.maxAge() != null
        && filter.minAge() > filter.maxAge()) {
    throw new IllegalArgumentException("minAge must not exceed maxAge");
}
~~~

Similarly, you should define rules for:

- Whether empty or whitespace-only strings are treated as no filter or as valid values.
- Whether duplicate elements in the city list should be deduplicated.
- Whether there is a limit on the number of alternatives in an `OR` group.
- Whether negative or out-of-domain age values are accepted.
- Whether comparison conditions need special handling when a property might not exist on a node.

Application-layer validation prevents generating nonsensical queries and clarifies the API contract. Parameter binding protects input values from being interpreted as syntax, but does not replace business validation.

## 9. When No Filters Are Provided

If all optional criteria are empty, there are three common policies:

| Policy | Implementation | When suitable |
|---|---|---|
| Return an empty list | Stop before rendering and executing the query | Search endpoints requiring at least one criterion |
| Return a limited default list | Build query without `WHERE`, add `ORDER BY` and `LIMIT` | Screens displaying a few recent records by default |
| Reject the request | Throw a validation error | APIs requiring users to provide at least one filter |

Avoid executing an unbounded `MATCH (p:Person) RETURN p` by default when users send an empty request. On large graphs, this can trigger an expensive query and return an unexpected volume of data.

## 10. Inspecting Rendered Cypher

During development, render the statement and inspect the Cypher structure before executing it. For each filter combination, verify:

- Unselected conditions are omitted from `WHERE`.
- Every parameter appearing in Cypher has a corresponding value in the bind map.
- `OR` groups are combined properly with `AND` groups.
- No label names, relationship types, or syntax snippets come directly from input.
- Queries with no filters follow the chosen policy.

You can write unit tests for `Statement` construction without connecting to Neo4j. Checking the rendered Cypher and parameter map separately catches structural errors before integration testing.

## 11. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Adding a condition even when the value is `null` | Query does not filter as intended or returns no results | Add the condition only when the filter has a value |
| Using a manually concatenated `WHERE` string | Hard to control syntax and prone to injection bugs | Use Cypher-DSL `Condition` and parameters |
| Chaining `AND`/`OR` without grouping | Query logic differs from business requirements | Build each condition group first, then combine groups |
| Calling `allOf` or `anyOf` with an empty list | No valid conditions to combine | Check the list before creating a group |
| Forgetting to add a value to the parameter map | Cypher has a placeholder without a bound value | Manage the condition and parameter in the same branch |
| Taking tenant or access permissions from the request | May allow unauthorized expansion of data scope | Obtain security conditions from server-side context |
| Allowing empty requests to run unbounded queries | Loads too many nodes and strains the system | Choose an explicit empty-filter policy |
| Using the DSL without checking the rendered query | Fails to catch wrong structure or missing parameters | Verify the statement and bind map in unit tests |

## 12. Self-Check

1. Why should a condition be omitted when its filter has no value instead of binding `null`?
2. When do you use `AND` versus `OR` in multi-choice filters?
3. Why should the city group be built with `OR` before combining it with mandatory criteria using `AND`?
4. How should `allOf` and `anyOf` handle an empty condition list?
5. Why should tenant ID and access-control conditions never be optional request filters?
6. What policies exist when a user submits a completely empty filter?
7. Why should you inspect the rendered Cypher and parameter map in unit tests?

Cypher-DSL helps build filters structurally instead of via string concatenation. Only add conditions that have values, group alternatives with `OR`, combine required groups with `AND`, and bind all values separately from syntax. This organization keeps queries flexible, testable, and clear in business logic.
