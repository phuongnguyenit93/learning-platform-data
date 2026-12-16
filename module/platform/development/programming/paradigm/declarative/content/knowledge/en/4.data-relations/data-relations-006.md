# Union, Intersection, Difference, and Operand Compatibility

## Objectives

After this lesson, you will be able to:

- Explain union, intersection, and difference over datasets under the relational model.
- Determine when two relations or two query results are compatible for set operations.
- Distinguish set semantics in relational algebra from the bag semantics commonly used in SQL.
- Write and read `UNION`, `INTERSECT`, and `EXCEPT` operations; recognize when `UNION ALL` is needed or when to handle via an anti-join.
- Understand how different languages and APIs express union, intersection, and difference.
- Test results using algebraic properties, boundary data, and data-type rules.

## 1. Set Operations in the Relational Data Model

A relation in the relational model can be viewed as a set of *tuples* conforming to a *schema*. Each tuple contains values for a set of attributes. For example, the `SinhVien` relation has a schema consisting of student ID and full name:

```text
SinhVien(ma_sv, ho_ten)
```

A relation does not contain two duplicate tuples under strict set semantics. Tuple order is also not part of a relation. This forms the basis for defining set operations.

Given two compatible relations R and S, there are three basic operations:

- **Union**: takes every tuple appearing in R or S.
- **Intersection**: takes tuples appearing in both R and S.
- **Difference**: takes tuples appearing in R but not in S.

Notation:

```text
R ∪ S   : union
R ∩ S   : intersection
R − S   : difference
```

These operations combine two datasets having the same shape. They differ from a **join**: union, intersection, and difference select or combine rows from compatible relations; joins pair rows based on a relationship between them and typically produce a schema with additional attributes.

### 1.1. Intuitive Example

Suppose there are two relations:

**R — Students enrolled in Programming**

| ma_sv | ho_ten |
|---|---|
| SV01 | An |
| SV02 | Bình |

**S — Students enrolled in Databases**

| ma_sv | ho_ten |
|---|---|
| SV02 | Bình |
| SV03 | Chi |

We obtain:

**Union R ∪ S**

| ma_sv | ho_ten |
|---|---|
| SV01 | An |
| SV02 | Bình |
| SV03 | Chi |

`SV02` appears only once because relations are treated as sets.

**Intersection R ∩ S**

| ma_sv | ho_ten |
|---|---|
| SV02 | Bình |

Only tuples present in both relations are retained.

**Difference R − S**

| ma_sv | ho_ten |
|---|---|
| SV01 | An |

Difference is directional: `R − S` keeps tuples in `R` that are not in `S`. Swapping the two operands produces a different result.

### 1.2. Definition by Membership Conditions

For every tuple t:

```text
t ∈ R ∪ S  if and only if  t ∈ R or t ∈ S
t ∈ R ∩ S  if and only if  t ∈ R and t ∈ S
t ∈ R − S  if and only if  t ∈ R and t ∉ S
```

This is a specification by membership relation. It states what the result must contain without prescribing whether the engine scans R or S first, uses a hash or sort structure, or stores results in a specific location.

## 2. Operand Compatibility

You cannot take the union, intersection, or difference of two arbitrary relations. The two operands must have compatible structures so that each tuple in one relation can be compared with tuples in the other.

In classical relational algebra, this condition is usually called **union compatibility**:

1. The two relations have the same number of attributes, also known as the same **degree**.
2. Attributes at corresponding positions have compatible value domains.

For example, a union can be performed between:

```text
SinhVien(ma_sv: Integer, ho_ten: String)
HocVien(ma_hv: Integer, ten_day_du: String)
```

if the corresponding columns have compatible domains and the data meaning can sit together in a single result relation. Different column names do not automatically invalidate a union; attributes can be renamed for clarity.

Conversely, the following relations are not directly compatible:

```text
SinhVien(ma_sv, ho_ten)
DiemThi(ma_sv, mon_hoc, diem)
```

One relation has two attributes, while the other has three. To combine them, explicitly specify which projection or transformation produces two results with the same structure. Do not drop columns arbitrarily just to make a statement execute if doing so loses business meaning.

### 2.1. Same Column Count Is Necessary, Not Sufficient

Consider two results:

```text
A(ma: Integer, ngay_sinh: Date)
B(ma: Integer, luong: Decimal)
```

Both have two columns, yet the second column represents two different concepts. Casting them to a common technical type does not make the data share the same meaning.

Compatibility must be evaluated at two levels:

- **Structural compatibility**: the count, positions, and data types of attributes can be combined.
- **Semantic compatibility**: corresponding attributes represent the same concept or a clearly defined general concept.

For example, two currency columns both typed as `Decimal`—where one is VND and the other is USD—still cannot be summed or merged without a conversion rule. Similarly, customer IDs from two systems can be combined only after identification and mapping rules are defined.

### 2.2. Attribute Position and Attribute Names

In the classical relational model, the schema defines attributes and domains; when writing a union, corresponding attributes are aligned. In SQL, set operators match columns by **position in the SELECT list**, not automatically by alias name.

For example:

```sql
SELECT student_id, full_name
FROM current_students

UNION

SELECT alumni_id, display_name
FROM alumni;
```

The first column of the second query is paired with the first column of the first query; the second column is paired with the second column. The aliases of the first query typically determine the result column names. Therefore, column order must be written deliberately.

To avoid confusion, choose and declare consistent aliases:

```sql
SELECT
    student_id AS id,
    full_name AS name
FROM current_students

UNION

SELECT
    alumni_id AS id,
    display_name AS name
FROM alumni;
```

Aliases help readers understand the result, while pairing rules still rely on position and the DBMS's type compatibility rules.

### 2.3. Data Types and Type Conversion

DBMSs generally require corresponding data types to be identical or convertible to a common type. Type inference and implicit casting rules depend on the DBMS.

For instance, one query returning `Integer` and the other returning `Decimal` may be converted to a common type. However, avoid relying on implicit casting when data meaning or precision matters.

You can use `CAST` to state intent explicitly:

```sql
SELECT CAST(product_id AS BIGINT) AS item_id
FROM products_a

UNION

SELECT CAST(item_id AS BIGINT) AS item_id
FROM products_b;
```

For decimals, date/times, Unicode strings, or DBMS-specific types, check conversion rules, precision, timezones, and collation. A conversion may be syntactically valid yet lose information or alter comparison behavior.

### 2.4. NULL Values and Comparison Rules

In SQL, `NULL` indicates an unknown or absent value under the SQL model. Ordinary comparisons such as `NULL = NULL` do not yield `TRUE`; they yield `UNKNOWN`.

Set operations, however, must decide when two rows count as duplicates to be removed or kept. When identifying duplicate rows for `UNION`, `INTERSECT`, and `EXCEPT`, SQL uses a "not distinct" equivalence rule: two `NULL` values in corresponding positions are treated as indistinguishable for set-operation row comparison.

This differs from a `WHERE col = NULL` predicate. To check for `NULL` in regular conditions, use `IS NULL` or `IS NOT NULL`.

## 3. What Properties Do Union, Intersection, and Difference Have?

Set operations possess useful algebraic properties. They help verify results and transform expressions when applicability conditions hold.

### 3.1. Properties of Union

- **Commutativity**: R ∪ S = S ∪ R.
- **Associativity**: (R ∪ S) ∪ T = R ∪ (S ∪ T).
- **Idempotence**: R ∪ R = R.
- **Identity element**: R ∪ ∅ = R.

These properties allow regrouping or reordering union operations without changing the resulting relation.

### 3.2. Properties of Intersection

- **Commutativity**: R ∩ S = S ∩ R.
- **Associativity**: (R ∩ S) ∩ T = R ∩ (S ∩ T).
- **Idempotence**: R ∩ R = R.
- **Identity element**: R ∩ U = R if R is a subset of the universe U under consideration.
- **Absorption**: R ∩ (R ∪ S) = R.

Union and intersection are duals. Swapping the roles of union and intersection preserves corresponding forms across many identities.

### 3.3. Properties of Difference

Difference is not commutative:

```text
R − S ≠ S − R   in the general case
```

Difference is also not associative such that parentheses can be dropped arbitrarily:

```text
(R − S) − T = R − (S ∪ T)
R − (S − T) can differ from (R − S) − T
```

Some useful identities:

```text
R − ∅ = R
∅ − R = ∅
R − R = ∅
R ∩ (S − T) = (R ∩ S) − T
R − (S ∪ T) = (R − S) ∩ (R − T)
R − (S ∩ T) = (R − S) ∪ (R − T)
```

If a universal set `U` exists, the complement of `R` is `U − R`. Without a defined universal set, do not speak of a "complement" as if every possible value were known.

### 3.4. Checking by Element Counts

For finite sets:

```text
|R ∪ S| = |R| + |S| − |R ∩ S|
|R − S| = |R| − |R ∩ S|
```

These are useful verification formulas under the set model. They cannot be applied directly to SQL row counts if the query uses bag semantics or involves row-multiplying operations.

## 4. Set Operations in SQL

SQL supports common set operators:

| Operator | Meaning | Removes Duplicate Rows? |
|---|---|---|
| UNION | Union of two query results | Yes, by default |
| UNION ALL | Concatenates all rows of two results | No |
| INTERSECT | Rows present in both results | Yes, by default |
| EXCEPT | Rows in left result but not in right result | Yes, by default |

Some DBMSs use `MINUS` instead of `EXCEPT`. Support for `INTERSECT`, `EXCEPT`, `ALL` variants, and specific typing rules varies by product and version.

### 4.1. UNION and UNION ALL

Example retrieving current students and alumni:

```sql
SELECT student_id AS id, full_name AS name
FROM current_students

UNION

SELECT alumni_id AS id, display_name AS name
FROM alumni;
```

`UNION` returns each distinct row once. The DBMS must perform deduplication; depending on the plan, it may use sorting, hashing, or another technique.

If the business wants to retain all occurrences, use `UNION ALL`:

```sql
SELECT student_id AS id, full_name AS name
FROM current_students

UNION ALL

SELECT alumni_id AS id, display_name AS name
FROM alumni;
```

`UNION ALL` typically avoids the deduplication step and can consume fewer resources. Still, the choice must follow data meaning: if a student appears in both sources, `UNION ALL` keeps both rows; `UNION` merges duplicate rows per SQL comparison rules.

### 4.2. INTERSECT

To find students present in both lists:

```sql
SELECT student_id AS id
FROM current_students

INTERSECT

SELECT alumni_id AS id
FROM alumni;
```

`INTERSECT` returns shared values and removes duplicates by default. It is useful when the business question is "which records appear in both result sets?"

If occurrence counts under bag semantics are needed, check `INTERSECT ALL` support and clarify the meaning of copy counts.

### 4.3. EXCEPT

To find current students not yet listed in alumni:

```sql
SELECT student_id AS id
FROM current_students

EXCEPT

SELECT alumni_id AS id
FROM alumni;
```

`EXCEPT` is directional. The result starts from the left query and excludes values present in the right query. Swapping the two queries answers a different question.

### 4.4. Result Ordering

Set operations do not guarantee row order on their own. To sort the final result, place `ORDER BY` at the combined query level:

```sql
SELECT student_id AS id
FROM current_students

UNION

SELECT alumni_id AS id
FROM alumni
ORDER BY id;
```

An `ORDER BY` after a set operator normally applies to the combined result. Some DBMSs restrict which column names or expressions may appear there; for complex sorting, wrap the combined result in an outer query.

## 5. SQL Uses Bags: Why Does UNION Differ from UNION ALL?

Classical relational algebra treats relations as sets, so a tuple appears at most once. In practice, SQL often treats intermediate results as **bags** (or *multisets*), meaning a row can appear multiple times.

For example, a source query may return:

| id |
|---|
| 1 |
| 1 |
| 2 |

Combined with another result:

| id |
|---|
| 2 |
| 3 |

the `UNION` result is:

| id |
|---|
| 1 |
| 2 |
| 3 |

Whereas `UNION ALL` is:

| id |
|---|
| 1 |
| 1 |
| 2 |
| 2 |
| 3 |

The difference matters when summing, counting, paginating, or preserving occurrence counts with business meaning.

### 5.1. Copy Counts with the ALL Variant

Suppose a row `t` appears `m` times in `A` and `n` times in `B`. Under standard bag semantics:

| Operation | Number of times `t` appears |
|---|---:|
| UNION ALL | m + n |
| INTERSECT ALL | min(m, n) |
| EXCEPT ALL | max(m − n, 0) |

Operators without `ALL` normally deduplicate and keep at most one copy of each result row.

Support for the `ALL` syntax on `INTERSECT` and `EXCEPT` is inconsistent across DBMSs. Verify with your DBMS before relying on this behavior.

### 5.2. Why Can DISTINCT Be Costly?

To remove duplicates, the engine must identify equivalent rows. It may:

- Sort by result columns and eliminate adjacent duplicates.
- Build a hash structure to recognize previously seen rows.
- Use another strategy suited to the data and plan.

These steps consume CPU and memory, and may incur I/O for large datasets. `UNION ALL` skips deduplication, though it still reads and combines both inputs.

Never assume `UNION` is always slower or faster than `UNION ALL` in every scenario. First choose the right semantics; then measure performance on representative data.

## 6. When to Use Set Difference, NOT EXISTS, or Anti-Join?

In SQL, the same question—"in A but not in B"—can be written with `EXCEPT`, `NOT EXISTS`, or an anti-join. They may be equivalent under certain conditions, yet their handling of `NULL`, duplicate rows, and column counts can differ.

### 6.1. Use EXCEPT When Comparing Entire Result Rows

```sql
SELECT customer_id
FROM customers_active

EXCEPT

SELECT customer_id
FROM customers_blocked;
```

This is clear when two results have compatible structures and you want a set difference across all selected columns.

### 6.2. Use NOT EXISTS When Testing Existence Relationships

```sql
SELECT c.customer_id
FROM customers_active AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM customers_blocked AS b
    WHERE b.customer_id = c.customer_id
);
```

`NOT EXISTS` expresses that no row in `B` satisfies the correlation condition with the current row of `A`. This is the standard way to write an anti-join on a business key.

If `A` contains duplicate rows, `NOT EXISTS` can preserve those copies. `EXCEPT` deduplicates by default. If matching semantics are required, consider `DISTINCT` or `EXCEPT ALL` depending on the goal.

### 6.3. Be Careful with NOT IN and NULL

For example:

```sql
SELECT c.customer_id
FROM customers_active AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM customers_blocked AS b
);
```

If the subquery returns a `NULL` value and no value matches the current `customer_id`, the `NOT IN` check can evaluate to `UNKNOWN`, discarding the row unexpectedly.

When keys may contain `NULL` or source data lacks a `NOT NULL` constraint, `NOT EXISTS` is usually easier to control. Still, verify whether `NULL` comparison semantics match business requirements.

## 7. How Do Union, Intersection, and Difference Differ from JOIN?

The two families of operations are often confused because both take multiple relations as inputs.

| Criterion | UNION / INTERSECT / EXCEPT | JOIN |
|---|---|---|
| Purpose | Select or combine compatible rows | Pair rows across relations by condition |
| Input requirement | Same column count and compatible types by position | Join condition or combination rule |
| Result shape | Same column shape as operands | Usually includes columns from both sides |
| Example | Combined ID list from two sources | Customers paired with orders |

For instance, to get a list of all customer IDs from two systems, use `UNION`. To display customer names together with their orders, use `JOIN`.

`JOIN` can simulate intersection or difference on keys, provided duplicates and `NULL`s are handled properly. Choose the operation matching the data question being answered.

## 8. Representation in Java and Collection APIs

In Java, `Set` types such as `HashSet` or `TreeSet` represent sets of elements and support corresponding operations:

```java
Set<Integer> a = Set.of(1, 2, 3);
Set<Integer> b = Set.of(2, 3, 4);

Set<Integer> union = new HashSet<>(a);
union.addAll(b);

Set<Integer> intersection = new HashSet<>(a);
intersection.retainAll(b);

Set<Integer> difference = new HashSet<>(a);
difference.removeAll(b);
```

Result:

```text
union        = {1, 2, 3, 4}
intersection = {2, 3}
difference   = {1}
```

The mutating methods update the receiver set, so the example makes a copy beforehand to preserve `A` and `B`. Calling `a.retainAll(b)` directly mutates `a`.

### 8.1. Using Stream to Build a Set Result

You can concatenate two sources and deduplicate:

```java
Set<String> allEmails = Stream.concat(
        currentUsers.stream(),
        invitedUsers.stream())
    .map(User::email)
    .collect(Collectors.toSet());
```

This expresses a pipeline whose final output is collected into a `Set`. Deduplication depends on the equality rules of the mapped elements—here, `String` email.

For custom objects, `Set` relies on `equals` and `hashCode` (for `HashSet`). If two objects represent the same customer without `equals`/`hashCode` keyed by customer ID, the set may keep both objects. Pick comparison keys aligned with business meaning.

### 8.2. Intersection and Difference in Java

You can filter by membership:

```java
Set<String> common = a.stream()
    .filter(b::contains)
    .collect(Collectors.toSet());

Set<String> onlyInA = a.stream()
    .filter(value -> !b.contains(value))
    .collect(Collectors.toSet());
```

With `HashSet`, `contains` is typically fast on average. If `b` is a large `List`, each `contains` call can take linear time; converting `b` to a `Set` beforehand can improve performance.

Notes:

- `Set` does not guarantee list-like iteration order. If order is required, choose a suitable structure such as `LinkedHashSet` or sort the result.
- `TreeSet` uses comparison rules to define uniqueness; a comparator inconsistent with `equals` can produce surprising behavior.
- Stream `distinct` relies on `equals`, while collecting into a `Set` also depends on the chosen `Set` implementation.
- The examples above have set semantics. To preserve occurrence counts, use `Collection`/`List` or a frequency-counting model instead of `Set`.

## 9. Logic Relations and Constraints

In logic programming, a relation can be represented by facts or predicates. If `R(x)` denotes membership in `R` and `S(x)` denotes membership in `S`, set operations correspond to logical conditions:

```text
R ∪ S : R(x) OR S(x)
R ∩ S : R(x) AND S(x)
R − S : R(x) AND NOT S(x)
```

This is an intuitive mapping between set algebra and predicate logic. However, how `NOT` executes depends on the inference model.

In a logic system under the *closed-world assumption*, an unprovable fact is normally treated as false within the domain under consideration. Under the open-world assumption, lacking a fact does not imply it is false. Consequently, difference via negation must clearly define its domain and inference assumptions.

In Datalog or rule systems with negation, conditions such as stratified negation may be required to avoid ill-defined negation cycles. A query like "R but not S" has stable meaning only when negation evaluation rules are well defined.

With a constraint solver, membership conditions can be represented via Boolean variables or constraints. For instance, selecting elements in `R` but not in `S` corresponds to selecting an element if it belongs to `R` and not `S`. The solver handles these conditions using the model and variable domains without necessarily materializing separate physical sets.

## 10. Compatibility in DSLs and Configuration

A DSL or API may offer union, intersect, and except operations for queries or datasets. To use them safely, understand how the API defines compatibility:

- Does it require the same column count?
- Are columns matched by position or by name?
- Are data types inferred, cast, or statically checked?
- Must two columns share the same business meaning?
- Does the result deduplicate or preserve occurrence counts?
- How are `NULL` and missing values compared?
- Is result order guaranteed?

Some typed APIs catch structural errors at compile time. Dynamic APIs or query builders may detect errors only when building or sending the query to the engine.

For desired-state configuration, union and intersection can also appear when merging resource lists, permissions, or selectors. Clarify merge rules: does list union deduplicate, which key identifies a resource, and how are conflicting configurations resolved? Do not equate concatenating two config arrays with set union without rules for identifying duplicates.

## 11. Testing Set Operations

Testing should cover correctness, operand structure, and multiplicity semantics.

### 11.1. Basic Data Cases

Use data with shared elements, distinct elements, empty sets, and identical sets:

| Case | Expectation |
|---|---|
| R and S disjoint | R ∩ S = ∅ |
| R and S identical | R ∪ S = R; R ∩ S = R; R − S = ∅ |
| S empty | R ∪ S = R; R ∩ S = ∅; R − S = R |
| R empty | R ∪ S = S; R ∩ S = ∅; R − S = ∅ |
| R is a subset of S | R ∩ S = R; R − S = ∅ |

### 11.2. Testing Compatibility

Test these scenarios:

- Different column counts.
- Incompatible data types.
- Types convertible to a common type with precision-loss risk.
- Columns with the same type but different meanings or units.
- Swapped column order.
- Different column names with compatible positions and domains.
- Strings with different collations or normalization rules.

The goal is to catch both structural and semantic errors. A query that runs successfully can still combine two incompatible kinds of data erroneously.

### 11.3. Testing Duplicates and NULL

In SQL, craft datasets with duplicate rows, `NULL` values, and near-duplicate rows to verify:

- Does `UNION` remove duplicate rows properly?
- Does `UNION ALL` retain all copies?
- Do `INTERSECT` and `EXCEPT` behave accurately on rows containing `NULL`?
- Is `NOT IN` affected by `NULL` in the subquery?
- Does `NOT EXISTS` retain left-side duplicates as required?

### 11.4. Verifying with Algebraic Identities

Verify the following properties on sample datasets:

```text
R ∪ S = S ∪ R
R ∩ S = S ∩ R
R ∪ R = R
R ∩ R = R
R − R = ∅
R − S = R ∩ (U − S)   if universal set U is defined
```

If two mathematically equivalent expressions yield different program outputs, inspect data types, `NULL`s, duplicate semantics, ordering, or side effects of functions used in the expressions.

## 12. Common Misconceptions

**"Two queries with the same number of columns can always be UNIONed."** Not enough. Corresponding data types must be compatible, and columns must align semantically.

**"SQL UNION keeps all rows."** Incorrect. `UNION` removes duplicate rows by default. Use `UNION ALL` to retain all copies.

**"INTERSECT and EXCEPT are just alternative spellings of JOIN."** Incorrect. They have set semantics and a different result shape from `JOIN`.

**"Swapping operand order never affects results."** True only for union and intersection in the set model. Difference is directional, so `R − S` generally differs from `S − R`.

**"Aliases decide which columns pair together in SQL."** Incorrect. Set operators pair columns by position; aliases primarily name output columns.

**"NULL always differs from NULL in every comparison."** Ordinary comparisons with `NULL` yield `UNKNOWN`, whereas set operations follow their own duplicate-detection rules. Do not mechanically apply `WHERE` rules to `UNION` or `INTERSECT`.

**"Java's Set automatically knows two objects with the same business ID are identical."** Incorrect. Duplicate detection depends on `equals`/`hashCode` or a comparator depending on the set implementation. Design equality rules appropriately.

**"Concatenating two configuration lists equals set union."** Not necessarily. List concatenation typically preserves duplicates; set union deduplicates by membership rules.

## 13. Process for Choosing and Applying Operations

When combining two data sources, follow this sequence:

1. **Identify the business question**: do you need all elements, shared elements, or elements only in the left source?
2. **Standardize structure**: align columns, order, data types, and consistent presentation names.
3. **Verify meaning**: do corresponding attributes share the same concept, unit, and identification rules?
4. **Choose duplicate semantics**: use set or bag semantics; should occurrence counts be kept?
5. **Define NULL and comparison rules**: how are missing values, collations, string normalization, and nullable keys handled?
6. **Select the operation/API**: `UNION`, `INTERSECT`, `EXCEPT`, `NOT EXISTS`, `Set`, or an appropriate pipeline.
7. **Test algebraic properties and edge cases**: empty sets, identical sets, duplicates, `NULL`, and type mismatches.
8. **Evaluate cost**: do deduplication, hashing, sorting, and data transfer have significant impact?

## Conclusion

Union, intersection, and difference are fundamental operations for combining or comparing structurally compatible datasets. Compatibility concerns not only column counts and types, but also attribute order, business meaning, and comparison rules.

Classical relational algebra uses set semantics; SQL typically has bag semantics, so `UNION` differs from `UNION ALL` and `ALL` variants follow specific multiplicity rules. Java `Set`, Stream, logic systems, DSLs, and configurations also represent them differently, especially around equality rules, ordering, and side effects.

Before applying an operation, normalize schemas, confirm each column's meaning, decide how duplicates and `NULL`s are handled, and verify with algebraic properties and edge cases. Clarifying these conditions ensures data combination retains its intended meaning when executed and optimized by the engine.
