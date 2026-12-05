# OPTIONAL MATCH, Missing Data, and Handling null

In Neo4j, a `MATCH` query only keeps rows where the graph pattern is found. However, many business requirements need to display an entity even when it has no related data yet: a list of users without a profile, projects without members, or orders without an assigned courier. Cypher provides `OPTIONAL MATCH` to handle this situation.

`OPTIONAL MATCH` works much like a left outer join in SQL: if the optional pattern does not match, the input row is still preserved and newly introduced variables in the pattern receive `null`. To use it properly, you need to understand how `OPTIONAL MATCH` interacts with `WHERE`, how Cypher handles `null`, and how multiple optional relationships affect the number of result rows.

## 1. Difference Between MATCH and OPTIONAL MATCH

Suppose the graph has `Person` and `Profile` nodes. A person may have a profile, but a profile is not required to exist yet.

```mermaid
flowchart LR
    A["Person: An"] -->|HAS_PROFILE| B["Profile: An's profile"]
    C["Person: Bình"]
    D["Person: Chi"] -->|HAS_PROFILE| E["Profile: Chi's profile"]
```

The following query only returns people who have a profile:

```cypher
MATCH (p:Person)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person, profile.bio AS bio
```

If `Bình` does not yet have a `HAS_PROFILE` relationship, that person does not appear in the results. `MATCH` requires the entire pattern to match.

Replace with `OPTIONAL MATCH`:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person, profile.bio AS bio
ORDER BY person
```

Illustrative result:

| person | bio |
|---|---|
| An | Loves reading |
| Bình | `null` |
| Chi | Loves jogging |

The row for `Bình` is kept. Because no matching `Profile` node was found, the `profile` variable holds `null`; the expression `profile.bio` also evaluates to `null`.

Key points to remember:

- `MATCH` drops the input row if the pattern does not match.
- `OPTIONAL MATCH` preserves the input row if the optional pattern does not match.
- Variables bound in earlier clauses retain their values.
- New variables introduced in the optional pattern receive `null` when there is no match.

`OPTIONAL MATCH` cannot restore rows already filtered out by an earlier `MATCH`. For example, if no `Person` node matches `MATCH (p:Person {id: $id})`, a subsequent optional clause will not fabricate a placeholder person to return.

## 2. null Represents Missing or Unknown Data

In Cypher, `null` represents missing or unknown data. It commonly appears when an optional pattern fails to match or when a node exists without the accessed property.

Both of the following situations can cause `profile.bio` to return `null`:

1. No matching `Profile` node exists, so `profile` is `null`.
2. A `Profile` node exists, but it does not have the `bio` property.

Therefore, checking only `profile.bio IS NULL` cannot distinguish between a missing node and a missing property. If you need to distinguish them, check the node variable first:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person,
       profile IS NULL AS missingProfile,
       profile.bio IS NULL AS missingBio
```

When `profile IS NULL` is `true`, no matching profile node exists. When `profile IS NULL` is `false` but `profile.bio IS NULL` is `true`, the profile node exists, but its `bio` property is missing or set to `null`.

### Checking for null Properly

Use `IS NULL` and `IS NOT NULL` to check:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person,
       profile IS NULL AS noProfile,
       profile IS NOT NULL AS hasProfile
```

Do not use `= null` or `<> null` to check. Comparisons with `null` generally evaluate to `null`, not `true` or `false`:

```cypher
RETURN null = null AS equality,
       null <> 'An' AS inequality,
       null IS NULL AS nullCheck
```

The first two expressions return `null`; the last expression returns `true`.

### Three-Valued Logic

Cypher uses three-valued logic: `true`, `false`, and `null` (unknown). When a required operand is missing, comparisons and many logical expressions can evaluate to `null`.

| Expression | Result | Explanation |
|---|---|---|
| `5 = 5` | `true` | The two values are equal |
| `5 = 7` | `false` | The two values are different |
| `null = 5` | `null` | Cannot determine the comparison |
| `NOT null` | `null` | Negating an unknown value remains unknown |
| `null IS NULL` | `true` | This is an explicit presence check |

In `WHERE`, only rows where the condition evaluates to `true` are kept. Conditions evaluating to `false` or `null` both cause the row to be dropped. This is why a property check can inadvertently filter out rows that `OPTIONAL MATCH` just preserved.

## 3. WHERE Attached to OPTIONAL MATCH

The placement of `WHERE` matters. When `WHERE` immediately follows a `MATCH` or `OPTIONAL MATCH`, it acts as part of that pattern's filtering condition.

For example, match only profiles with status `PUBLIC`:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
WHERE profile.status = 'PUBLIC'
RETURN p.name AS person, profile.bio AS bio
```

The `WHERE` condition here restricts which profiles are allowed to match. If a person has no public profile, their row is still kept with `profile = null`. This also happens if the person has profiles, none of which have status `PUBLIC`.

You can place the condition directly inside the pattern to make the intent even clearer:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile {status: 'PUBLIC'})
RETURN p.name AS person, profile.bio AS bio
```

Conversely, if you want to keep only people who have a public profile, filter after moving into a `WITH` scope:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
WITH p, profile
WHERE profile.status = 'PUBLIC'
RETURN p.name AS person, profile.bio AS bio
```

In this query, `WHERE` after `WITH` filters the generated rows. For a person without a profile, `profile.status = 'PUBLIC'` evaluates to `null`, so the row is dropped. As a result, only people with public profiles remain.

Choose the condition placement based on business meaning:

- Condition governing which related entity may match: place `WHERE` right after `OPTIONAL MATCH` or put the condition inside the pattern.
- Condition deciding whether to keep the result row itself: place `WHERE` after `WITH` or in a subsequent filtering step.

## 4. Replacing null with a Default Value

When displaying data, applications often need a human-readable fallback instead of `null`. The `coalesce()` function returns the first non-`null` expression:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person,
       coalesce(profile.bio, 'Bio not updated yet') AS bio
```

If `profile` does not exist or `bio` is missing, the `bio` column receives the default string. If `bio` has a value, that value is preserved.

You can use `CASE` when multiple branches are needed:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person,
       CASE
           WHEN profile IS NULL THEN 'No profile yet'
           WHEN profile.bio IS NULL THEN 'Bio not updated yet'
           ELSE profile.bio
       END AS profileDescription
```

`coalesce()` fits cases where you just need a fallback value. `CASE` fits cases where the output depends on multiple conditions or needs to distinguish different kinds of missing data.

Do not mechanically replace every `null` with a default value. In some business domains, `null` represents an important state such as unassigned, unverified, or not yet provided. Preserve that information if the application layer needs to distinguish it from a real value.

## 5. Combining Multiple OPTIONAL MATCH Clauses

A query may need multiple optional relationship branches. For example, a person may have a profile and may belong to one or more teams:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
OPTIONAL MATCH (p)-[:MEMBER_OF]->(team:Team)
RETURN p.name AS person,
       profile.bio AS bio,
       team.name AS team
ORDER BY person, team
```

If the person has no profile, `profile` is `null`. If the person belongs to no team, `team` is `null`. Optional branches are evaluated against the existing rows, so the row count can grow according to the combinations of matches.

For instance, a person with two matching profiles and three teams will produce six combined profile-and-team rows. This happens because each pattern expansion adds rows for every match. When querying multiple one-to-many branches, check cardinality to avoid inflating counts or aggregations.

### Aggregating Each Branch Before Expanding the Next

If the goal is to retrieve independent lists of teams and profiles, aggregate the first branch before querying the next:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
WITH p, collect(DISTINCT profile.bio) AS bios
OPTIONAL MATCH (p)-[:MEMBER_OF]->(team:Team)
RETURN p.name AS person,
       bios,
       collect(DISTINCT team.name) AS teams
ORDER BY person
```

`WITH` creates a boundary between the two steps. Profiles are gathered into the `bios` list per person before querying teams; as a result, the two sets do not cross-multiply. `DISTINCT` removes duplicate values in the lists.

In Cypher, `collect()` ignores `null` values. Consequently, if there is no matching profile, `collect(profile.bio)` returns an empty list rather than a list containing a `null` element. Similarly, `collect(team.name)` returns `[]` when there are no matching teams.

## 6. Counting and Aggregating with Missing Data

When using `OPTIONAL MATCH` with aggregate functions, distinguish between the number of rows and the number of entities actually found:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
RETURN p.name AS person,
       p.id AS personId,
       count(*) AS rowCount,
       count(profile) AS profileCount,
       collect(profile) AS profiles
ORDER BY person
```

For a person without a profile, the optional row still exists:

| Expression | Value when no profile exists | Meaning |
|---|---:|---|
| `count(*)` | `1` | Counts remaining result rows |
| `count(profile)` | `0` | Counts non-`null` `profile` values |
| `collect(profile)` | `[]` | Collects non-`null` values into a list |

If you need to count profiles, use `count(profile)` or count the appropriate relationship variable. `count(*)` counts rows, so it cannot substitute for the count of related entities when using `OPTIONAL MATCH`.

If a person has multiple relationships leading to the same profile node, or multiple query branches produce duplicate rows, consider `count(DISTINCT profile)` and `collect(DISTINCT profile)` to count or collect unique entities. Use `DISTINCT` only when deduplication matches the business requirement.

## 7. Common Mistakes

### Accidentally Turning OPTIONAL MATCH into MATCH

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
WITH p, profile
WHERE profile.status = 'PUBLIC'
RETURN p, profile
```

The condition after `WITH` drops rows where `profile = null`. If the goal is to keep everyone and only retrieve public profiles when present, move the condition directly after `OPTIONAL MATCH`.

### Comparing Directly with null

```cypher
// Do not use this to find people without a profile
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
WHERE profile = null
RETURN p
```

The comparison `profile = null` evaluates to `null`, so it fails to select the intended rows. Use:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
WHERE profile IS NULL
RETURN p
```

### Counting Rows Instead of Nodes

`count(*)` still counts rows where the `profile` variable is `null`. If you are counting profile nodes, use `count(profile)` or `count(DISTINCT profile)` as appropriate.

### Overlooking Row Multiplication

When chaining multiple one-to-many branches, the total row count can equal the product of each branch's matches. If you need independent lists, aggregate each branch with `WITH` before expanding the next one.

### Assuming null Only Comes from OPTIONAL MATCH

A non-existent property also reads as `null`. Therefore, when business logic must distinguish a missing node from a missing property, check both the node and the property rather than checking only the property expression.

## 8. Applying in Spring Data Neo4j

Spring Data Neo4j lets you use Cypher with `@Query` in repositories. For example, a screen may need a list of people along with their profile information if available:

```java
public interface PersonProfileView {
    String getPerson();
    String getBio();
}

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        OPTIONAL MATCH (p)-[:HAS_PROFILE]->(profile:Profile)
        RETURN p.name AS person, profile.bio AS bio
        ORDER BY p.name
        """)
    List<PersonProfileView> findPeopleWithOptionalProfile();
}
```

In this example, `PersonProfileView` is an application-defined projection type for receiving the returned data. A projection can be an interface or DTO suited to how your version of Spring Data Neo4j maps query results. Declare matching attributes/aliases and verify node, relationship, or scalar mapping according to the chosen projection type.

If a repository returns the `Person` entity, the query must return the graph structure SDN needs to map that entity. `OPTIONAL MATCH` can supply related nodes when they exist; when absent, the related data is `null`. If you only need fields like a person's name and bio, a projection usually communicates intent more clearly than mapping a full entity.

When missing data represents a business state, decide clearly which layer is responsible for turning it into a display value. Cypher can use `coalesce()` or `CASE`; a service or DTO can also handle `null` values. Choose one consistent place to handle this so one API does not return an empty string while another returns `null` for the same case.

## 9. Decision Flow for Querying Optional Data

When writing a query with optional data, ask yourself step by step:

1. Which primary entity must always appear? Use `MATCH` to select the primary entity.
2. Which relationships might not exist yet? Use `OPTIONAL MATCH` for those branches.
3. Does the filter condition apply to the pattern or the entire result row? Place `WHERE` in the right spot.
4. Do you need to distinguish a missing node from a missing property? Check the node variable and property separately.
5. Should the result return `null`, a default value, or an empty list? Choose `IS NULL`, `coalesce()`, `CASE`, or `collect()` accordingly.
6. Are there multiple one-to-many branches? Check row cardinality and aggregate per branch with `WITH` when needed.
7. Are you counting rows or nodes/relationships? Pick `count(*)`, `count(variable)`, or `count(DISTINCT variable)` for the exact target.

## 10. Self-Check Exercise

Suppose the graph has three people: An has one public profile; Bình has no profile; Chi has one profile with status `PRIVATE`.

1. Who does the query `MATCH (p:Person)-[:HAS_PROFILE]->(profile:Profile) RETURN p` return?
2. If you change `MATCH` to `OPTIONAL MATCH`, how many rows are returned when each person has at most one profile?
3. With `WHERE profile.status = 'PUBLIC'` placed immediately after `OPTIONAL MATCH`, who still appears?
4. If you move that condition below `WITH p, profile`, who remains?
5. Why is `profile = null` not the right way to find people without a profile?
6. When no profile exists, what do `count(*)`, `count(profile)`, and `collect(profile)` return respectively?
7. One person has two profiles and three teams. Why can two consecutive `OPTIONAL MATCH` clauses produce six rows?

Once you can answer these questions, you can deliberately choose between `MATCH` and `OPTIONAL MATCH`, place conditions in the right scope, and handle `null` without accidentally losing entities or miscounting data.
