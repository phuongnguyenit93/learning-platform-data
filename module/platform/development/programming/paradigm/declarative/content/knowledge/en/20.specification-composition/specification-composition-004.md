# Distinguishing Semantic Composition from String Concatenation

When an application needs to combine multiple conditions, two approaches are easily confused. The first is concatenating text fragments, such as joining SQL strings or DSL expressions. The second is composing structured specifications with clear rules, such as AND-ing two predicates, combining two nodes in a query tree, or combining two schemas using `allOf`.

Both approaches can produce final text that looks identical, yet they do not provide the same level of guarantees. String concatenation operates only on characters; it does not understand data types, expression scope, operator precedence, parameters, table relationships, or the meaning of each condition. Semantic composition combines components according to domain rules: `A AND B` is the intersection of two conditions, a typed query node accepts only valid operands, and a schema union clearly specifies which variants an instance may belong to.

In declarative programming, a specification is a statement of intent that an engine can interpret. Good composition preserves the structure and meaning of each part, enabling safe validation, optimization, reuse, and rendering of the final representation. This article focuses on the difference between **semantic composition** and **textual concatenation**, especially across Java predicates, SQL, query builders, DSLs, and schemas.

## 1. String Concatenation Knows Characters, Not Meaning

Suppose an order search screen has two conditions:

- Include only paid orders.
- Total amount greater than 500,000 VND.

A direct SQL string concatenation approach:

~~~java
String where = "status = 'PAID'";
where += " AND total > 500000";

String sql = "SELECT * FROM orders WHERE " + where;
~~~

This code produces a SQL string. That string might run in a simple example, but the program has no separate structure to know that `status` is an enum, `total` is a decimal, how the two conditions are grouped, or which values are user input.

When optional filters are added, code often grows into multiple string-appending branches:

~~~java
String where = "WHERE 1 = 1";

if (status != null) {
    where += " AND status = '" + status + "'";
}
if (minTotal != null) {
    where += " AND total >= " + minTotal;
}
if (customerName != null) {
    where += " AND customer_name LIKE '%" + customerName + "%'";
}
~~~

Here, data and SQL syntax are mixed together. If a value contains quotes or special SQL fragments, the query can fail or have unintended conditions injected. Furthermore, manual string concatenation forces parentheses, whitespace, aliases, and operator precedence to be managed by hand.

String concatenation is still a valid operation for generating text. The problem is treating a text string as if it were already a typed and validated specification.

## 2. Semantic Composition Combines Conditions by Their Algebra

A predicate describes a true/false condition on a value. Two predicates can be combined using logical operators:

~~~java
import java.math.BigDecimal;
import java.util.function.Predicate;

Predicate<Order> paid =
    order -> order.status() == OrderStatus.PAID;

Predicate<Order> highValue =
    order -> order.total().compareTo(new BigDecimal("500000")) > 0;

Predicate<Order> eligible = paid.and(highValue);
~~~

`eligible` means an `Order` is selected only if both `paid` and `highValue` are true. The program composes two predicate objects through an API with defined semantics, rather than concatenating two pieces of Java source code as strings.

The code snippet assumes the application's `Order` and `OrderStatus` types already exist. `Predicate` and `BigDecimal` are standard Java types; the example merely illustrates condition composition.

Basic operators:

| Combinator | Meaning |
|---|---|
| `A.and(B)` | Both A and B are true |
| `A.or(B)` | Either A or B is true |
| `A.negate()` | A is not true |
| `allOf(A, B, C)` | All conditions must be true |
| `anyOf(A, B, C)` | At least one condition is true |

For pure predicates, familiar algebraic rules apply:

- AND is associative: `(A AND B) AND C` is equivalent to `A AND (B AND C)`.
- OR is associative.
- AND and OR are commutative in pure Boolean logic: `A AND B` is equivalent to `B AND A`.
- `true` is the identity element of AND; `false` is the identity element of OR.
- De Morgan's laws apply: `NOT (A AND B)` is equivalent to `NOT A OR NOT B`.

These rules form the basis for engines to normalize or optimize specifications. However, they preserve meaning only when expressions have matching semantics and do not rely on side effects or evaluation order.

## 3. Composition Does Not Mean Calling Functions Sequentially

In Java, `Predicate.and` and `Predicate.or` use short-circuit evaluation:

~~~java
Predicate<Order> eligible = paid.and(highValue);
~~~

If `paid` returns false, `highValue` does not need to be called. If `paid` returns true, `highValue` is then evaluated. This is the semantics of the Java API.

Therefore, predicates should be pure and side-effect-free. Do not write:

~~~java
Predicate<Order> first = order -> {
    auditLog.add("checked status");
    return order.status() == OrderStatus.PAID;
};
~~~

and assume `auditLog` always receives an entry for every order when composed with another predicate. Short-circuiting can skip the second branch; changing composition order can alter side effects.

In SQL, the optimizer can alter the order or manner in which conditions execute. Do not rely on condition A definitely running before B to guard an expression with side effects or potential errors. SQL predicates should express data conditions rather than using implicit execution order as part of business logic.

## 4. Parentheses and Precedence Are Part of Semantics

Consider the condition:

~~~sql
tenant_id = ?
AND status = ?
OR total > ?
~~~

Under standard precedence, AND is evaluated before OR. The expression means:

~~~sql
(tenant_id = ? AND status = ?)
OR total > ?
~~~

If the intent is to retrieve only data belonging to the current tenant, and within that tenant select orders that are paid or have a high total, the correct expression must be:

~~~sql
tenant_id = ?
AND (status = ? OR total > ?)
~~~

The two expressions are not equivalent. The first expression could allow an order with a high `total` from another tenant to leak into the results. If the tenant condition is a security boundary, a grouping bug becomes a data leak vulnerability.

An AST or query builder that keeps AND/OR nodes and separate operands can generate the proper parentheses. With string concatenation, the author must manually ensure every fragment has the right precedence in every composition context.

## 5. Parameterize Data Instead of Interpolating into SQL

Do not concatenate user data into SQL. Use bind parameters:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.math.BigDecimal;

String sql = """
    SELECT id, status, total
    FROM orders
    WHERE status = ?
      AND total >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, status.name());
    statement.setBigDecimal(2, minTotal);

    try (ResultSet rows = statement.executeQuery()) {
        // Read results.
    }
}
~~~

Bind parameters keep data separate from SQL syntax. Values cannot turn into operators or SQL statements. The database driver handles passing values with the appropriate types.

Parameter binding generally applies only to **values**, not to replacing table names, column names, keywords, or sort directions. If the user selects a sort field, map it through an allowlist:

~~~java
String sortColumn = switch (requestedSort) {
    case "created" -> "created_at";
    case "total" -> "total";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

String sql = "SELECT id, total FROM orders ORDER BY " + sortColumn;
~~~

The column name here comes from a fixed set of values controlled by the application. Never concatenate arbitrary strings from requests into SQL structure.

Text blocks in the example require Java 15 or newer. Switch expressions in the sort example require Java 14 or newer; with older toolchains, an equivalent switch statement can be used.

Parameter binding protects values, but is not enough on its own for good query composition. The system still needs to manage types, aliases, parentheses, joins, projections, pagination, and fragment composition rules.

## 6. A Query AST Preserves Structure Rather Than a Single String

An AST (Abstract Syntax Tree) represents the structure of an expression. A query predicate can be modeled as:

~~~text
And
├── Equal
│   ├── Column(status)
│   └── Parameter(PAID)
└── GreaterThan
    ├── Column(total)
    └── Parameter(500000)
~~~

The `And` node knows it has two operands; `Equal` knows it compares a column with a parameter; `GreaterThan` knows the ordering relation. The engine can type-check and generate SQL:

~~~sql
(status = ?) AND (total > ?)
~~~

The values `PAID` and `500000` are kept in a separate parameter list. If nodes are reordered or nested inside more conditions, the engine still has enough structure to emit parentheses and bind parameters.

A query AST can be processed across multiple stages:

1. Parse or accept specification nodes.
2. Validate field names, types, and allowed operators.
3. Normalize expressions and group conditions.
4. Select appropriate joins or subqueries.
5. Render SQL along with the parameter list.
6. Pass the query to the database driver for execution.

This is a critical distinction: the engine can optimize structure because it understands nodes, whereas an arbitrary SQL string would have to be re-parsed after concatenation.

## 7. Typed Query Builders Clarify Valid Operands

A builder API can express queries using Java types:

~~~java
QuerySpec<Order> spec = Query.from(Order.class)
    .where(allOf(
        equal(Order_.status, OrderStatus.PAID),
        greaterThan(Order_.total, new BigDecimal("500000"))
    ))
    .orderBy(descending(Order_.createdAt))
    .limit(50)
    .build();
~~~

`Query`, `QuerySpec`, `allOf`, `equal`, and the fields in the example illustrate a typed DSL; these are not standard JDK APIs. A generated static metamodel like `Order_.total` lets the compiler check fields and value types at levels string field names cannot.

A good query builder typically keeps separate:

- Source entity/table.
- Predicate tree.
- Projection/select list.
- Join graph.
- Grouping and aggregates.
- Sort order.
- Limit/offset or cursor.
- Parameter values.

These components have their own interaction rules. A builder should not simply concatenate disjoint SQL snippets and hope the result is always valid.

## 8. Spring Data JPA Specification Is an Example of Predicate Composition

Spring Data JPA provides `Specification<T>` to describe query conditions over the Criteria API. Specifications can be composed using `and`, `or`, and `not`:

~~~java
import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.jpa.domain.Specification;

Specification<Order> paid =
    (root, query, cb) ->
        cb.equal(root.get("status"), OrderStatus.PAID);

Specification<Order> highValue =
    (root, query, cb) ->
        cb.greaterThan(
            root.<BigDecimal>get("total"),
            new BigDecimal("500000"));

Specification<Order> searchable = paid.and(highValue);

List<Order> result = orderRepository.findAll(searchable);
~~~

`paid` and `highValue` describe predicates on the Criteria API. `and` creates a combined specification; `findAll` is where the repository executes the query. Constructing a specification does not itself query the database.

The advantage is that conditions can be named, tested separately, and reused. For example, `paid`, `createdAfter(date)`, or `belongsToTenant(tenantId)` can be composed per use case.

In production code, prefer a static metamodel or typed helpers instead of property name strings if the project supports them. At the same time, be careful with joins, fetches, `distinct`, and count queries; simple composition of two predicates does not guarantee that two specifications can arbitrarily add joins/fetches without producing wrong queries or duplicate rows.

## 9. Domain Specifications and Query Specifications Are Not Identical

The name `Specification` is used for several abstractions:

- **Domain specification** answers whether an object satisfies a business rule, such as whether a customer qualifies for a tier upgrade.
- **Query specification** describes conditions for a database to select rows, such as orders with status `PAID`.
- **Validation specification** describes conditions an input or object must satisfy.
- **Policy specification** describes a policy for an engine to enforce, such as retries or access control.

They may share the idea of predicates and composition, yet their semantics should not be mixed. A domain specification can call pure logic on an already-loaded object; a query specification is translated into database expressions; a validation specification produces violations; a policy specification may require its own engine and lifecycle.

For example, a domain rule calling `customer.hasCreditLimitFor(amount)` may depend on aggregate state. You cannot automatically translate every such Java method into a SQL predicate. If you want database execution, express the rule using structures the query engine understands.

## 10. Schema Composition: allOf, anyOf, and oneOf

Schemas also have explicit composition semantics:

| Keyword | Meaning |
|---|---|
| `allOf` | Instance must satisfy all subschemas |
| `anyOf` | Instance must satisfy at least one subschema |
| `oneOf` | Instance must satisfy exactly one subschema |
| `not` | Instance must not satisfy the subschema |

For example, a profile must satisfy both an identity schema and a contact schema:

~~~json
{
  "allOf": [
    { "$ref": "#/$defs/identity" },
    { "$ref": "#/$defs/contact" }
  ]
}
~~~

This is logical composition by the validator. It does not mean concatenating the JSON text of the two schemas into one object, nor does it mean the validator automatically creates a merged schema. The validator must apply all subschemas to the same instance; the instance must satisfy every set of constraints.

In modern JSON Schema versions, composition with `allOf` can interact subtly with `additionalProperties` because each subschema evaluates properties within its own scope. If you need to control extra fields after applying branches, choose the appropriate dialect and keyword (such as `unevaluatedProperties` in drafts that support it), and test with a real validator.

With `oneOf`, if an instance accidentally matches two branches, the result is still invalid. Therefore, when designing a union, use a discriminator or mutually exclusive conditions so branches stay clear.

## 11. Composing Configuration Requires Merge Rules, Not File Concatenation

Two YAML files can declare different parts of configuration:

~~~yaml
# base
service:
  timeout: 2s
  retries: 3
~~~

~~~yaml
# production override
service:
  timeout: 5s
~~~

The configuration system can merge them into:

~~~yaml
service:
  timeout: 5s
  retries: 3
~~~

This result depends on the merge rules of the configuration engine: maps may deep merge, scalars may be overridden, lists may be replaced or appended, and null may carry special meaning. Concatenating two files into one YAML string does not automatically yield correct merge semantics.

When combining configs, specify precedence, merge strategy per data type, handling of missing/null/empty values, and provenance of the final values. After merging, bind to a typed configuration object and validate before the application uses it.

## 12. AND/OR Operators on Data with NULL

Boolean logic in Java typically has two values: true/false. SQL has three-valued logic: TRUE, FALSE, and UNKNOWN. Comparisons with NULL typically yield UNKNOWN:

~~~sql
status = NULL
~~~

This is not how to check for null; you must use `IS NULL`. When combining predicates, UNKNOWN affects AND, OR, and NOT. For example:

~~~sql
NOT (email = 'a@example.com')
~~~

If `email` is NULL, the inner expression is UNKNOWN and `NOT UNKNOWN` remains UNKNOWN. That row is not selected by `WHERE`.

Therefore, you cannot always replace a query predicate with a Java `Predicate` and expect identical results when data is nullable. Define null semantics and use `IS NULL`, `COALESCE`, or explicit predicates where appropriate. A query AST should preserve SQL-specific operators instead of assuming all conditions are two-valued Booleans.

## 13. Composition of Joins and EXISTS Must Preserve Row Scope

A subtle bug arises when combining conditions over child collections. Suppose we need to find orders that have **one line item** with both product A and quantity greater than 10.

The right meaning is:

~~~sql
WHERE EXISTS (
    SELECT 1
    FROM order_line line
    WHERE line.order_id = orders.id
      AND line.product_code = ?
      AND line.quantity > ?
)
~~~

However, if you concatenate two conditions into two separate `EXISTS` clauses:

~~~sql
WHERE EXISTS (
    SELECT 1 FROM order_line line
    WHERE line.order_id = orders.id
      AND line.product_code = ?
)
AND EXISTS (
    SELECT 1 FROM order_line line
    WHERE line.order_id = orders.id
      AND line.quantity > ?
)
~~~

an order can satisfy the first condition via one line item and the second condition via a different line item. The result no longer requires the same line to satisfy both conditions.

Composition must preserve variable scope and identity. In logic, this is the difference between:

~~~text
EXISTS line: (productIsA(line) AND quantityAbove10(line))
~~~

and:

~~~text
(EXISTS line: productIsA(line))
AND
(EXISTS line: quantityAbove10(line))
~~~

The two expressions are not equivalent. The query builder must explicitly express join aliases, correlation, and `EXISTS` scope; you cannot simply join two fragments that share the same table name.

## 14. Filter Composition Order Differs from Sort Order

Pure AND/OR predicates may follow commutative laws, but query clauses do not always commute.

- `WHERE` filters rows before results are returned.
- `ORDER BY` determines the observed order of results.
- `LIMIT` or `OFFSET` selects a subset of ordered results.
- `GROUP BY` changes data granularity by aggregating rows.
- `HAVING` filters groups after aggregation.

Example:

~~~sql
SELECT *
FROM orders
ORDER BY created_at DESC
LIMIT 10;
~~~

This is not equivalent to taking 10 arbitrary rows first and then sorting them. A builder must store query clauses structurally and emit SQL according to the grammar, rather than concatenating them in the order methods happen to be called.

When combining multiple sort specifications, establish clear rules: append sort keys, replace the entire sort, or prioritize user-selected sorting. When combining pagination, maintain a stable order (typically with a unique tie-breaker) to avoid duplicate or skipped records across pages.

## 15. Parameter Order and Fragment Composition

A query fragment can contain placeholders and a list of values. If you only concatenate SQL strings and forget to combine parameter lists in the exact matching order, the query will bind the wrong data.

Conceptual example:

~~~text
Fragment A:
  SQL: status = ?
  params: [PAID]

Fragment B:
  SQL: total > ?
  params: [500000]

Combined:
  SQL: (status = ?) AND (total > ?)
  params: [PAID, 500000]
~~~

If SQL fragments are combined in order B then A while the parameter list remains A then B, values are bound to the wrong placeholders. A good fragment abstraction bundles syntax with parameters, data types, and required metadata, providing a combined operation that keeps them together.

With named parameters, handle duplicate names or isolate namespaces per fragment. If two fragments both declare `:status` with different values, merging maps could overwrite one value. The query engine should rename parameters or detect collisions instead of silently picking one.

## 16. DSLs Must Parse into Structure Before Composition

If a user enters a filter in a DSL:

~~~text
status = PAID AND (total > 500000 OR priority = HIGH)
~~~

do not concatenate this string directly into SQL. A safer pipeline:

~~~text
DSL text
   |
   v
Tokenizer / Parser
   |
   v
Syntax tree (AST)
   |
   v
Type and field validation
   |
   v
Semantic specification
   |
   v
Query planner / SQL renderer
   |
   v
SQL + bound parameters
~~~

The parser handles grammar and precedence; the type checker verifies field/operator compatibility; the semantic layer enforces permissions and limits; the renderer translates the AST into SQL with parameter binding.

For example, `total > 'abc'` may be syntactically valid yet fail type checking because `total` is decimal. `DROP TABLE orders` may be valid SQL, yet is not part of the permitted filter grammar. Separating DSL grammar from SQL prevents turning user input into arbitrary SQL execution.

## 17. DSL Allowlists and Capabilities

A DSL allowing users to select fields should use a published field catalog:

| DSL Field | Type | Allowed Operators |
|---|---|---|
| `status` | `OrderStatus` | `=`, `IN` |
| `total` | `BigDecimal` | `=`, `>`, `>=`, `<`, `<=` |
| `createdAt` | `Instant` | `>`, `>=`, `<`, `BETWEEN` |
| `customerName` | `String` | `=`, `CONTAINS` |

Not every field permits every operator. For instance, `CONTAINS` on a decimal makes no sense; `IN` on a field may need a maximum list size limit.

The DSL should also cap AST depth, condition count, list sizes, and query execution time. An expression can be syntactically valid and well-typed yet still trigger an overly expensive query. Semantic composition must be paired with authorization and resource limits.

## 18. Do Not Let User Composition Bypass Security Conditions

Suppose the system must always restrict data to the current tenant. The tenant condition is a server-controlled predicate; the user filter is an untrusted predicate.

Safe meaning:

~~~text
tenantScope AND userFilter
~~~

If `userFilter` is:

~~~text
status = PAID OR total > 500000
~~~

it must be grouped as:

~~~text
tenantScope AND (status = PAID OR total > 500000)
~~~

Never allow `userFilter` to OR its way outside the tenant scope. Preferably, the server constructs a dedicated security node and combines it via the AST API, without letting clients submit a raw query string capable of altering structure.

Similarly, soft-delete predicates, row-level access, region boundaries, and resource ownership must be attached at an authoritative server layer. Do not rely on the UI hiding filters or the client sending `tenantId`.

## 19. Composition May Require Normalization and Optimization

When specifications are kept in structured form, the engine can perform steps such as:

- Eliminating identity conditions, e.g., `A AND true` becomes `A`.
- Simplifying contradictions, e.g., `A AND NOT A` becomes `false` if semantics permit.
- Merging conditions on the same field into a range or `IN`.
- Normalizing parentheses and precedence.
- Splitting predicates into those pushable to the database and those evaluated in the application.
- Choosing appropriate joins, subqueries, or index strategies.

Optimizations must preserve semantics. For example, `A AND false` can simplify to `false` in pure Boolean logic; however, if `A` has side effects or observable error behavior, dropping `A` changes behavior. Therefore, declarative specifications should describe pure conditions and keep side effects in separate execution steps.

## 20. Composition Laws Are Verification Tools

Several laws can serve as property tests for a predicate builder:

| Law | Relationship |
|---|---|
| Identity AND | `A AND true = A` |
| Identity OR | `A OR false = A` |
| Annihilator AND | `A AND false = false` |
| Annihilator OR | `A OR true = true` |
| Idempotence | `A AND A = A`; `A OR A = A` |
| De Morgan | `NOT(A AND B) = NOT A OR NOT B` |

These laws must be evaluated over the semantic domain the builder promises. In SQL, NULL and UNKNOWN make some transformations differ from two-valued Booleans. In queries with joins, duplicate rows, or null extensions, transformations between `EXISTS`, `JOIN`, and `DISTINCT` also require equivalence proofs.

You can generate sample data, run both pre-optimization and post-optimization expressions, and compare result sets. For a DSL parser, property tests can check parse-render-parse round-trips or verify that the AST preserves precedence when parentheses are added.

## 21. Distinguishing Composition from Merge and Override

Composition typically combines multiple specifications according to a meaningful operation. Merge/override typically unifies configuration data sources according to precedence. Concatenation merely joins text.

| Operation | Question to Answer |
|---|---|
| Composition | By which operation do two specifications combine? AND, OR, `allOf`, pipeline, or sequence? |
| Merge | When the same key appears in multiple sources, how are they combined? |
| Override | Which source has authority to replace another source's value? |
| Concatenation | In what order are strings joined and who guarantees valid syntax? |

For example, two config lists may be appended, replaced, or merged by key. There is no single default semantics valid for all data types. For predicates, combining A and B could be AND or OR; it must be explicitly chosen rather than inferred from string concatenation order.

## 22. When Is String Concatenation Acceptable?

String concatenation is appropriate when the result is genuinely text and components are already controlled:

- Formatting log messages or display content.
- Constructing filenames from sanitized segments.
- Building SQL statements from allowlisted keywords/identifiers while keeping data in bind parameters.
- Generating documents or text output from content blocks.

Even when using strings, define encoding, escaping, delimiters, normalization, and length limits. If a string represents a language with a grammar or will be executed, parse/validate it or use a structured API instead of directly interpolating untrusted data.

Not every string concatenation is SQL injection. Risk arises when untrusted data enters syntactic positions or when code fails to control grammar. Nevertheless, query ASTs and parameter binding remain easier to verify and extend as query logic grows complex.

## 23. Testing Composition by Meaning

Tests should not only assert on generated SQL strings. Verify the semantics of the specification:

1. AND composition returns only elements satisfying all conditions.
2. OR composition returns elements satisfying at least one condition.
3. Parentheses and precedence are preserved accurately.
4. Parameter values are bound in the right order or under the right names.
5. Type-mismatched fields/operators are rejected before execution.
6. DSL input cannot construct nodes or identifiers outside the allowlist.
7. Tenant/security predicates are always grouped outside user filters.
8. Join/EXISTS preserves the scope of each variable and related row.
9. Null semantics match the real database.
10. Sort, grouping, limit, and pagination have defined composition order.
11. AST optimizations do not alter result sets.
12. Two specifications can be reused without mutating each other's state.

For SQL, integration tests against a database matching the deployment environment are often necessary because dialects, NULL semantics, collations, and optimizers differ across DBMSs. Builder unit tests remain valuable for checking ASTs and parameter lists before execution.

## 24. Common Design Pitfalls

- Directly concatenating user input into SQL or executable DSLs.
- Joining fragments without keeping parameter values and bind order aligned.
- Forgetting parentheses when combining AND/OR.
- Assuming predicate evaluation order in SQL.
- Putting side effects inside Java `Predicate` or callbacks that can short-circuit.
- Using arbitrary string field names instead of an allowlist or metamodel.
- Combining two separate `EXISTS` clauses when the business requires the same child row to match both conditions.
- Using `JOIN` that multiplies rows while forgetting `distinct` or pagination semantics.
- Concatenating `ORDER BY`, `LIMIT`, and `GROUP BY` as grammar-free text snippets.
- Letting client filter `OR` escape outside tenant/security predicates.
- Treating SQL NULL as Boolean false.
- Treating domain specifications as if they automatically translate to SQL.
- Optimizing ASTs without verifying semantics before and after.
- Treating merge/override as synonymous with composition.

## 25. How to Read a Composition API

When reviewing a query builder, predicate API, schema DSL, or specification framework, ask:

1. Is each component a typed object or just a string?
2. Is the combination operator explicitly defined as AND, OR, `allOf`, sequence, or merge?
3. How are precedence and scope represented?
4. Are parameter values kept separate from the statement?
5. Where are fields and operators type-checked or allowlisted?
6. Do null semantics match the target data domain?
7. Can composition reorder or skip a branch?
8. Do callbacks have side effects or depend on evaluation order?
9. By what rules are query clauses like joins, sorts, grouping, and pagination combined?
10. At which authoritative layer is security/tenant scope applied?
11. Can the engine normalize or optimize structure while preserving results?
12. Are there tests proving the equivalence of transformations?

Semantic composition preserves the structure, types, and rules of each specification; string concatenation only combines characters. When using predicate algebra, ASTs, query builders, or schema composition, the engine can validate operands, preserve precedence, bind data, and optimize while safeguarding contracts. When text generation is required, control the grammar and keep data separate from syntax. Clearly distinguishing these two approaches enables specifications to be composed, reused, and executed safely without losing their original meaning.
