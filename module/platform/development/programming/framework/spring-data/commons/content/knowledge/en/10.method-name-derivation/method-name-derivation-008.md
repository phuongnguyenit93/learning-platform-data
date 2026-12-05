# Distinct, IgnoreCase, and AllIgnoreCase

## 1. Three Keywords, Three Scopes of Impact

Derived method names in Spring Data do not only describe properties and operators. They can also contain keywords that alter how results are selected or how values are compared. Within this group, `Distinct`, `IgnoreCase`, and `AllIgnoreCase` are easily mistaken for the same kind of option, whereas they affect different parts of the query.

- `Distinct` expresses a requirement for distinct results according to how the data store module executes the query.
- `IgnoreCase` requests case-insensitive comparison for one specific property condition.
- `AllIgnoreCase` requests applying case-insensitive mode to all applicable properties in the condition part.

`Distinct` is not a string normalization rule. `IgnoreCase` does not merge records that share the same name. `AllIgnoreCase` also does not turn every data type into a string or change how results are sorted.

In Spring Data Commons, the method name parser provides the common structure for recognizing these elements. The data store module is responsible for translating that structure into a query and determining actual support levels. Having a keyword recognized by the parser is not enough to conclude that every data store executes it identically.

This lesson uses Spring Data JPA to illustrate concrete behavior. For other modules, cross-check keyword support, return types, and comparison rules of that module.

## 2. Reading a Method Name Part by Part

Consider the method:

```java
List<Person> findDistinctByLastNameIgnoreCase(String lastName);
```

It can be read in sequence:

| Component | Role |
| --- | --- |
| `find` | Data-retrieval intent |
| `Distinct` | Requests distinct results |
| `By` | Begins the condition part |
| `LastName` | Property path to compare |
| `IgnoreCase` | Comparison mode of the condition on `lastName` |

The method name does not say "get a list of unique last names converted to lowercase." The return type is `List<Person>`, so the result objects in the JPA example remain `Person` entities.

Compare with:

```java
List<Person> findByFirstNameAndLastNameAllIgnoreCase(
        String firstName, String lastName);
```

Here `AllIgnoreCase` applies to the applicable properties in the condition part, including both `firstName` and `lastName`. It does not modify only the property sitting right before the marker.

A readable position for the whole-predicate marker is at the end of the condition chain, before `OrderBy` if present:

```java
List<Person> findByFirstNameAndLastNameAllIgnoreCaseOrderByIdAsc(
        String firstName, String lastName);
```

Case-insensitivity markers do not turn `And` into `Or`, do not add grouping parentheses, and do not alter user or tenant data scoping.

## 3. Model and Data Used in the Examples

Suppose the application has the following JPA entity, using Jakarta Persistence:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "people")
public class Person {
    @Id
    private Long id;

    private String firstName;
    private String lastName;
    private Integer age;

    protected Person() {
    }

    public Person(Long id, String firstName, String lastName, Integer age) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.age = age;
    }

    public Long getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public Integer getAge() {
        return age;
    }
}
```

Illustrative data:

| id | firstName | lastName | age |
| --- | --- | --- | --- |
| 1 | An | Tran | 25 |
| 2 | an | Tran | 25 |
| 3 | AN | tran | 31 |
| 4 | Binh | Tran | 25 |
| 5 | An | Trần | 25 |
| 6 | An | Tran | 25 |

The result tables below assume standard case-sensitive and accent-sensitive string comparison, with ASCII letter case conversion working as expected. This is an assumption for reading the examples, not a universal default across all databases.

If your environment's collation is already case-insensitive or accent-insensitive, some comparison results may differ. Verify against your real project's database engine, mapping, and collation.

The two rows with id 1 and 6 have the same first name, last name, and age, yet they are still two distinct entities. This is a key point for understanding `Distinct`.

## 4. Distinct: Distinct Over What?

### 4.1. Entity Results vs. Single Property Values

With a JPA repository returning entities:

```java
import java.util.List;
import org.springframework.data.repository.Repository;

public interface PersonRepository extends Repository<Person, Long> {
    List<Person> findDistinctByLastName(String lastName);
}
```

The query intent can be pictured in JPQL as:

```sql
select distinct p
from Person p
where p.lastName = :lastName
```

This is JPQL illustrating semantics, not a promise of the exact SQL string the provider will generate.

With input `"Tran"`, entities with ids 1, 2, 4, and 6 are all retained. They share the same last name but have different identifiers. `Distinct` does not merge them into one person and does not pick one representative row for last name `Tran`.

If there is no join multiplying rows and each entity naturally appears only once, adding `Distinct` may make no difference to the returned list of entities.

### 4.2. Role When Relationships Multiply Rows

Suppose the model is extended with a `roles` relationship, where each role has a `name` property. One person can be both `EDITOR` and `REVIEWER`.

```java
List<Person> findDistinctByRolesNameIn(Collection<String> roleNames);
```

This example requires the corresponding relationship model and importing `java.util.Collection`. It illustrates the case where a join can produce multiple intermediate rows pointing to the same person when several roles match the filter.

`Distinct` expresses the request for distinct entity results. Do not treat the fact that a provider deduplicated results in one execution path as proof that every similar query behaves the same way.

Nor should you add `Distinct` to mask a broken join or missing condition. First ensure the relationship, filters, and returned result unit are modeled correctly.

### 4.3. Subject Text Does Not Select Columns Automatically

Do not write a name like `findDistinctLastNameByFirstName` and infer that the framework will automatically run `select distinct lastName`. Descriptive text in the subject does not replace projection contracts and data selection mechanisms.

If you want a list of distinct last-name values in JPA, declare it explicitly:

```java
import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;

public interface PersonNameRepository extends Repository<Person, Long> {
    @Query("select distinct p.lastName from Person p")
    List<String> findDistinctLastNameValues();
}
```

Under the stated data and collation assumptions, the value set is `Tran`, `tran`, `Trần`. The order is unspecified because the query has no `order by`.

`org.springframework.data.jpa.repository.Query` is a JPA annotation, not a generic query annotation to use verbatim across every Spring Data module.

## 5. IgnoreCase: Modifier for One Condition

### 5.1. Single String Property

```java
List<Person> findByFirstNameIgnoreCase(String firstName);
```

With input `"an"`, the illustrative result contains ids 1, 2, 3, 5, and 6. Name comparison ignores differences between `An`, `an`, and `AN` according to the execution environment's rules.

In Spring Data JPA, this comparison is typically expressed by converting both sides to the same case, such as the idea:

```sql
upper(p.firstName) = upper(:firstName)
```

This explains JPA behavior, not a promise of identical translation across every data store. SQL, functions, collation, and provider details must be checked in the real configuration.

`IgnoreCase` affects comparison; it does not update stored data. Results can still contain the original `An`, `an`, or `AN` values.

### 5.2. Multiple Conditions with Only One Ignoring Case

```java
List<Person> findByFirstNameIgnoreCaseAndLastName(
        String firstName, String lastName);
```

Calling with `("an", "Tran")` yields ids 1, 2, and 6 under the example's assumptions:

- `firstName` is compared case-insensitively.
- `lastName` still uses normal comparison rules.
- Id 3 is excluded because the last name is `tran` rather than `Tran` under the assumed case-sensitive environment.
- Id 5 is excluded because the last name has a diacritic: `Trần`.

If you want both conditions to ignore case, you can place a marker on each condition individually:

```java
List<Person> findByFirstNameIgnoreCaseAndLastNameIgnoreCase(
        String firstName, String lastName);
```

Or use `AllIgnoreCase` as shown in the next section.

### 5.3. Combining with Other String Operators

In modules that support it, the marker can combine with string operators:

```java
List<Person> findByLastNameContainingIgnoreCase(String fragment);
```

`Containing` decides the substring matching style; `IgnoreCase` decides case handling. The two meanings should be read separately.

Do not infer that every operator or every property type can be combined with `IgnoreCase`. Nor treat parser recognition of the name as proof that the query is fully supported by the provider.

## 6. AllIgnoreCase: Applying to All Applicable Properties

### 6.1. Two String Properties

```java
List<Person> findByFirstNameAndLastNameAllIgnoreCase(
        String firstName, String lastName);
```

With `("an", "tran")`, matching ids are 1, 2, 3, and 6. Both first and last names are compared case-insensitively; id 5 still does not match under the accent-sensitive assumption.

For the string conditions in the JPA example, this is equivalent in intent to placing `IgnoreCase` on each condition. It helps avoid forgetting a marker when a method has several properties needing the same comparison mode.

### 6.2. String Property and Numeric Property

```java
List<Person> findByFirstNameAndAgeAllIgnoreCase(
        String firstName, Integer age);
```

In JPA, `firstName` is a string so case-insensitive mode can be applied. `age` is numeric, so it is still compared numerically under its corresponding operator.

With `("an", 25)`, the illustrative id set is 1, 2, 5, and 6. Id 3 is excluded because age is 31, not because of how the name is capitalized.

`AllIgnoreCase` does not convert numbers into strings and does not turn the number 25 into a value with upper/lowercase concepts. The word "All" must be understood with the qualifier "all applicable properties."

Conversely, the following explicit request is invalid for an `Integer` property in JPA:

```java
// Invalid example for an Integer property in JPA.
List<Person> findByAgeIgnoreCase(Integer age);
```

With the local `IgnoreCase` marker, JPA requires the ability to apply case handling to that specific property. Do not expect it to silently ignore the request as whole-method application may do when possible. When the error is detected also depends on the application's query initialization and execution process.

### 6.3. Do Not Assume IgnoreCase for Every Type Stored as Text

An enum, UUID, or domain type with a converter may be stored as text in the database, yet the Java property type is not necessarily `String`. That does not automatically guarantee derived queries support `IgnoreCase` on that property.

Evaluate the property type seen by the query module, converters, and execution mechanics. If you need to search by a normalized text key, you may need a property or query designed explicitly for that purpose.

## 7. Combining Distinct with IgnoreCase

```java
List<Person> findDistinctByLastNameIgnoreCase(String lastName);
```

The two markers solve two independent concerns:

1. `IgnoreCase` determines how `lastName` is compared to find matching entities.
2. `Distinct` requests distinct results over the selected expression.

With `"tran"`, the illustrative entity set has ids 1, 2, 3, 4, and 6. All of them are kept because they have different identifiers, even the two people sharing identical first name, last name, and age values.

There is no automatic step converting every last name to `tran` and returning only one person. If you need a list of normalized last names, a different result expression must be specified.

In JPA, it can be declared explicitly:

```java
@Query("select distinct lower(p.lastName) from Person p")
List<String> findDistinctLowercaseLastNames();
```

Under the lesson's data and collation assumptions, the result set is `tran` and `trần`. These are values produced by the `lower` expression, no longer `Person` entities or the original display values.

If the product wants to group multiple spellings together while still displaying a representative spelling, an additional rule is needed to choose the representative. For instance, it might prioritize a verified name or a canonical business record. Writing `Distinct` alone cannot decide that rule.

## 8. CountDistinctBy Does Not Mean Counting Distinct Property Values

Consider the methods:

```java
long countByLastNameIgnoreCase(String lastName);

long countDistinctByLastNameIgnoreCase(String lastName);
```

An easy misconception is assuming the second method counts the number of distinct last-name spellings. For a simple JPA entity with key `id` as in the example, derived count distinct counts distinct entity identifiers, rather than automatically changing the expression to `count(distinct lastName)`.

You can picture the count distinct query intent in this case as JPQL:

```sql
select count(distinct p.id)
from Person p
where upper(p.lastName) = upper(:lastName)
```

With `"tran"`, both methods return 5 on the illustrative data: ids 1, 2, 3, 4, and 6. Without a join multiplying rows, adding distinct by identifier does not necessarily lower the count.

When the real goal is to count distinct last-name values across the dataset, express it explicitly in JPA:

```java
@Query("select count(distinct p.lastName) from Person p")
long countDistinctLastNameValues();
```

Under the case-sensitive and accent-sensitive assumptions, the count is 3: `Tran`, `tran`, `Trần`. This property-value counting expression is not the contract of `countDistinctByLastNameIgnoreCase`.

Distinguish further:

| Business Question | Unit to Count |
| --- | --- |
| How many people have a matching last name? | Entities or person identifiers |
| How many distinct last-name values exist per DB rules? | Property values |
| How many last-name groups exist after normalization? | Normalized group keys under an explicit policy |
| How many matching association rows exist? | Rows or association pairs, which may differ from person count |

Counting over a property expression also has rules for `null` values; do not equate it with counting all entities. If you need to count a "no last name yet" group, describe the exact meaning and expression separately.

Do not generalize this JPA count distinct example into a universal implementation across every data store. Other modules may have different rules or limitations; composite keys and queries with joins also require separate verification.

## 9. Markers in the Name Do Not Fix a Declared Query

The markers studied here belong to method-name derivation. If a declared query or named query is selected for execution, the primary semantics reside in that query.

The following JPA example has a misleading name:

```java
@Query("select p from Person p where p.lastName = :lastName")
List<Person> findByLastNameIgnoreCase(
        @Param("lastName") String lastName);
```

Do not expect the `IgnoreCase` suffix alone to insert case-conversion functions into the declared JPQL. The `=` operator in the query and the actual collation determine how this query compares values.

If the intent is to compare using case conversion in JPA, write it explicitly:

```java
@Query("select p from Person p "
     + "where upper(p.lastName) = upper(:lastName)")
List<Person> searchByLastNameWithoutCase(
        @Param("lastName") String lastName);
```

The snippets use `org.springframework.data.jpa.repository.Query` and `org.springframework.data.repository.query.Param` on an appropriate repository interface.

Similarly, having `Distinct` in the method name is not a reliable way to inject `distinct` into a declared query that lacks it. The name, query expression, and return type must express the same contract.

This point helps when debugging: before dissecting each keyword in a method name, confirm whether the method actually uses derived queries, a declared query, or an implementation fragment.

## 10. IgnoreCase When Filtering Differs from IgnoreCase When Sorting

Consider the method:

```java
List<Person> findByFirstNameAllIgnoreCaseOrderByLastNameAsc(
        String firstName);
```

`AllIgnoreCase` affects applicable condition parts, here `firstName`. It does not turn `OrderByLastNameAsc` into case-insensitive sorting.

If you need such dynamic sorting, Spring Data can express it via `Sort.Order`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.asc("lastName").ignoreCase(),
        Sort.Order.asc("id"));

Pageable request = PageRequest.of(0, 20, sort);
Page<Person> page = repository.findByFirstNameIgnoreCase("an", request);
```

The corresponding repository needs the method:

```java
Page<Person> findByFirstNameIgnoreCase(
        String firstName, Pageable pageable);
```

This is a sort request that must be supported by the module and property type, not a guarantee that every data store executes it identically. The secondary key `id` provides deterministic ordering when name values are equal under the sort criterion.

Separate three questions clearly:

- Which condition uses case-insensitive comparison?
- Are distinct results requested, and distinct over which expression?
- By which rules are results sorted?

None of the three markers in this lesson answers all three questions for you automatically.

## 11. Distinct, Pagination, and Projections Must Share the Same Semantics

### 11.1. Data Pages and Total Counts

A JPA repository might have the method:

```java
Page<Person> findDistinctByLastNameIgnoreCase(
        String lastName, Pageable pageable);
```

The caller expects a page of distinct people matching the condition and a total corresponding to that same set of people. If joins are added or you switch to a declared query, verify whether the data query and the count query still count the same result unit.

Cases needing attention include:

- The data query deduplicates rows, while the count query counts joined rows.
- The count query misses a filter present in the data query.
- Limits are applied at a step incompatible with the desired deduplication.
- The provider handles collection fetch joins and pagination in specific ways.

Do not read a list, deduplicate with a `Set` afterward, and use that list length as the `Page` total. Doing so can leave pages short of elements, drop data, or produce a total inconsistent with the full matching set.

### 11.2. Projection Is Not Arbitrary Deduplication

If you change `List<Person>` to a projection containing only first and last names, the actual select expression can change according to the module's projection mechanism. Conclusions about distinctness for an entity-returning query cannot be applied untouched to every projection.

Two people with different ids can produce identical DTO contents. Yet DTO equality does not automatically mean the framework deduplicates DTOs using Java `equals`. Check the selected expression, how the module builds results, and the count query if present.

If the requirement is "each first-name and last-name pair appears only once," express that value set explicitly via a projection and query supported by the module. Do not return entities hoping `Distinct` will ignore identifiers on its own.

### 11.3. Distinct with OrderBy Can Face DB Constraints

Some combinations of `distinct`, sort expressions, and select lists can hit database engine or provider restrictions. For example, sorting by a case-conversion expression must be examined alongside the actual select list.

You do not need to guess SQL details to write every repository, yet when this combination causes an error or poor performance, inspect the generated query and the data store's contract. Renaming the method does not replace that analysis step.

## 12. Collation, Unicode, and Data Normalization

### 12.1. Case-Insensitive Differs from Accent-Insensitive

`IgnoreCase` requests ignoring case differences. It does not automatically strip diacritics, remove whitespace, merge punctuation, or fix typos.

Under the lesson's assumptions, `Tran` and `tran` match a case-insensitive comparison; `Trần` remains a different value. If the DB's collation is accent-insensitive, actual results may be broader than this assumption.

Similarly, these markers do not mean automatically calling `trim`. If a column type or DB rule handles whitespace specially, understand that behavior rather than attributing it to `IgnoreCase`.

### 12.2. DB Rules Can Differ from Java Rules

Do not validate a query merely by lowercasing strings in Java and concluding the database must compare the same way. Case-conversion functions, collation, and Unicode handling belong to the query execution environment.

For person names, place names, or multilingual identifiers, use test data representative of the languages your product supports. A few ASCII pairs do not fully prove Unicode semantics.

### 12.3. Normalization Policies Should Be Explicitly Named

If business rules require a lookup key or unique key following a stable rule, you can design a dedicated normalized property. For instance, `emailKey` expresses the comparison key, while `email` keeps the display value.

Then determine:

- The normalization rule and where it is applied when writing data.
- How legacy data and policy changes are handled.
- Indexes or constraints protecting that key.
- Consistency across write, search, and duplicate-check paths.

This is a data modeling decision. Adding `IgnoreCase` to a method does not replace that entire policy.

### 12.4. Queries Are Not Uniqueness Constraints

`findDistinct...` does not prevent storing duplicate data. `existsByEmailIgnoreCase` also does not guarantee only one account per email under business rules.

Two concurrent creation requests can both check that no record exists and then both write. If uniqueness is required, there must be a constraint and conflict-handling mechanism suited to the data store, consistent with the chosen case/normalization policy.

## 13. Execution Costs Must Be Checked

### 13.1. Functions on Columns and Indexes

In JPA, a condition of the form `upper(column) = upper(parameter)` may use indexes differently from direct column comparisons. Standard indexes do not automatically guarantee optimal performance for every case-conversion expression.

Depending on the database engine, you may need an expression index, an appropriate collation, or an indexed normalized key. There is no single configuration to apply unchanged across every data store.

Inspect execution plans with representative data. Do not conclude that having `IgnoreCase` always makes queries slow, or that adding an arbitrary index solves everything.

### 13.2. Distinct Can Add Extra Work

The database may need extra execution steps to guarantee distinct results. Cost depends on row count, data width, joins, indexes, and the optimizer.

Therefore, add `Distinct` when the contract requires it. Do not use the marker as a default option on every method to mask not understanding the query.

### 13.3. Do Not Optimize by Breaking the Contract

If the goal is a list of distinct last names, an appropriate scalar or projection query may fit better than loading full entities and processing in memory.

However, when changing execution strategy, preserve all filter conditions, normalization rules, ordering, and total information the caller actually needs. Reducing data volume by dropping a requirement is not a functionally equivalent optimization.

## 14. Behavior Table and Cases to Verify

The results below use the stated data and collation assumptions; the order of ids is solely for easy cross-reference, not an order guaranteed by the repository without sorting.

| Method and Arguments | Expected Result in the Example |
| --- | --- |
| `findByFirstNameIgnoreCase("an")` | Ids 1, 2, 3, 5, 6 |
| `findByFirstNameIgnoreCaseAndLastName("an", "Tran")` | Ids 1, 2, 6 |
| `findByFirstNameAndLastNameAllIgnoreCase("an", "tran")` | Ids 1, 2, 3, 6 |
| `findByFirstNameAndAgeAllIgnoreCase("an", 25)` | Ids 1, 2, 5, 6 |
| `findDistinctByLastNameIgnoreCase("tran")` | Ids 1, 2, 3, 4, 6 |
| `countByLastNameIgnoreCase("tran")` | 5 people |
| `countDistinctByLastNameIgnoreCase("tran")` | 5 distinct person identifiers in the JPA illustration |
| Query `select distinct p.lastName` | Set `Tran`, `tran`, `Trần` |
| Query `select distinct lower(p.lastName)` | Set `tran`, `trần` |
| Query `count(distinct p.lastName)` | 3 property values |

When implementing in a real project, also verify:

- Strings differing only in case and strings with diacritics in supported languages.
- Two entities with different ids sharing identical first name, last name, and age.
- Relationships that can produce multiple joined rows for the same entity.
- Numeric properties in an `AllIgnoreCase` method.
- `null`, empty, and whitespace inputs under the method contract.
- Entity-returning queries vs. scalar or projection queries.
- Data pages, counts, and ordering when multiple values are equal.
- Declared queries whose names contain markers that the query expression does not implement.

`AllIgnoreCase` does not mean ignoring `null` parameters. Derived queries and declared queries may handle `null` differently; if the application does not accept such inputs, check explicitly at the appropriate boundary.

Tests that merely call a mocked repository do not prove collation, case-conversion functions, or count queries work correctly. Those properties must be verified against the real module and data store.

## 15. Self-Assessment Scenarios

### A. Unique Last-Name List

The product wants a selector of distinct last names. The repository currently returns `List<Person>` from `findDistinctByLastNameIgnoreCase` and the UI reads each element's `lastName`.

Explain why duplicate entries can still appear. Propose a suitable result contract and state the decisions needed regarding case, diacritics, and display spelling.

### B. Counting People or Counting Last Names?

A report uses `countDistinctByLastNameIgnoreCase("tran")` and expects `1` because everyone belongs to one last-name group when ignoring case.

Identify what unit the JPA derived query is actually counting, why the expectation is wrong, and how to restate the requirement before writing a new query.

### C. Numbers IgnoreCase Too

A repository has `findByFirstNameAndAgeAllIgnoreCase`. A teammate wants to change it to `findByFirstNameIgnoreCaseAndAgeIgnoreCase` to be "more explicit."

Explain the difference for an `Integer` property in JPA. State the proper way to express it if only the name needs to ignore case.

### D. Right Filter but Wrong Order

Name search already uses `AllIgnoreCase`, yet the UI receives last names in an unexpected order in an environment with case-sensitive sorting.

Distinguish the filtering contract from the sorting contract. State how to express the sorting requirement along with a secondary key and what to verify in the data store module.

### E. Method Name and Declared Query Contradict Each Other

A method named `findByLastNameIgnoreCase` has a `@Query` comparing only `p.lastName = :lastName`. It returns different results across two environments with different collations.

Explain why the name does not automatically fix the declared query. Propose how to align the contract and what test data is needed before fixing the implementation.