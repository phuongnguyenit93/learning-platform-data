# Building a Query Expression Tree in Java and Interpreting It for Results

In this hands-on exercise, we build a small query language in Java. Users construct an **expression tree** describing the data to read, filter conditions, columns to project, computed expressions, sort order, and result limit. An interpreter traverses that tree, applies the operations to sample data, and returns results.

The goal is to experience directly how declarative programming separates "what data to retrieve" from "how to execute each step." The expression tree is structured data; the interpreter is the engine that understands that data. When the specification changes, we can construct a different tree without rewriting the entire processing algorithm.

This lesson uses Java 17 or later to leverage `record`, `sealed interface`, and pattern matching for `instanceof`. No external libraries are needed. The example processes an in-memory order list, though the structure can be extended into a DSL, SQL planner, or large-scale data processing engine.

## 1. Expected Outcomes

After this exercise, you will be able to:

- Distinguish query specification from query execution.
- Design a typed AST for fields, literals, arithmetic operations, and predicates.
- Build a query by composing nodes instead of writing processing loops directly.
- Write an interpreter that evaluates an AST against each record.
- Implement filter, projection, computed fields, ordering, and limit.
- Test results, empty inputs, filter conditions, and arithmetic operations.
- Identify limitations of an initial interpreter and propose an optimizer or new backend.

## 2. Realistic Problem

We have a list of orders with the following fields:

| Field | Type | Meaning |
|---|---|---|
| `id` | `long` | Order ID |
| `customer` | `String` | Customer name |
| `status` | `String` | Order status |
| `quantity` | `long` | Item quantity |
| `unitPriceCents` | `long` | Unit price in cents |

Reporting requirements:

1. Include only orders with status `PAID`.
2. Keep only orders with total amount greater than 2,000 cents.
3. Compute `totalCents = quantity * unitPriceCents`.
4. Return order ID, customer, and total amount.
5. Sort by total amount descending.
6. Return at most 10 rows.

We could write imperative code using loops, but this lesson expresses the requirements above as an AST and lets an interpreter execute them.

## 3. Environment Setup

Install JDK 17 or later and verify:

```bash
java -version
javac -version
```

Create a file named `DeclarativeQueryDemo.java`. The entire example fits into a single file for easy execution and observation. Neither Maven nor Gradle is required.

## 4. Designing the AST Nodes

An AST (*Abstract Syntax Tree*) is the structured representation of a specification. We need two groups of nodes:

- `ValueExpr<T>` represents values such as fields, literals, or arithmetic expressions.
- `Predicate` represents boolean conditions such as comparisons, AND, OR, and NOT.

Using generic `ValueExpr<T>` lets the compiler enforce partial type compatibility. For example, `GreaterThan` accepts only two numeric expressions `ValueExpr<Long>`; it will not directly accept a string expression.

```java
sealed interface ValueExpr<T>
    permits TextField, TextLiteral, LongField, LongLiteral,
            MultiplyLong, AddLong {}

record TextField(TextColumn column) implements ValueExpr<String> {}
record TextLiteral(String value) implements ValueExpr<String> {}
record LongField(LongColumn column) implements ValueExpr<Long> {}
record LongLiteral(long value) implements ValueExpr<Long> {}

record MultiplyLong(ValueExpr<Long> left, ValueExpr<Long> right)
    implements ValueExpr<Long> {}

record AddLong(ValueExpr<Long> left, ValueExpr<Long> right)
    implements ValueExpr<Long> {}

sealed interface Predicate
    permits EqualsText, GreaterThan, And, Or, Not {}

record EqualsText(ValueExpr<String> left, ValueExpr<String> right)
    implements Predicate {}

record GreaterThan(ValueExpr<Long> left, ValueExpr<Long> right)
    implements Predicate {}

record And(Predicate left, Predicate right) implements Predicate {}
record Or(Predicate left, Predicate right) implements Predicate {}
record Not(Predicate inner) implements Predicate {}
```

`sealed interface` restricts which nodes may implement it. Whenever a new expression type is added, it must be explicitly listed in `permits`; this informs the interpreter of the exact set of nodes it must handle.

## 5. Declaring the Schema for Records

Do not let queries access fields by arbitrary string names like `row.get("someField")`. We use enums to define valid fields:

```java
enum TextColumn {
    CUSTOMER,
    STATUS
}

enum LongColumn {
    ID,
    QUANTITY,
    UNIT_PRICE_CENTS
}

record Order(
    long id,
    String customer,
    String status,
    long quantity,
    long unitPriceCents
) {}
```

Enums prevent typos in column names and establish an allowlist of fields accessible to the DSL. In production systems, the schema can be generated from metadata or a registry, but fields and types still must be validated before execution.

## 6. Describing Ordering and Projection

A projection gives a name to an output expression. For example, `totalCents` aliases the product of quantity and unit price. Ordering specifies the sort key expression and ascending/descending direction.

```java
enum Direction {
    ASC,
    DESC
}

record Projection(String alias, ValueExpr<?> expression) {
    Projection {
        Objects.requireNonNull(alias);
        Objects.requireNonNull(expression);
        if (alias.isBlank()) {
            throw new IllegalArgumentException("alias must not be blank");
        }
    }
}

record OrderBy(ValueExpr<Long> key, Direction direction) {
    OrderBy {
        Objects.requireNonNull(key);
        Objects.requireNonNull(direction);
    }
}
```

`ValueExpr<?>` lets projections return different types. The interpreter evaluates each expression and puts the result into a map under its alias. In larger systems, the map can be replaced with a statically typed output schema.

## 7. Packaging the Full Query into QueryPlan

`QueryPlan` holds the condition, projection list, optional ordering, and row limit.

```java
record QueryPlan(
    Predicate where,
    List<Projection> projections,
    Optional<OrderBy> orderBy,
    long limit
) {
    QueryPlan {
        Objects.requireNonNull(where);
        projections = List.copyOf(projections);
        orderBy = Objects.requireNonNull(orderBy);

        if (projections.isEmpty()) {
            throw new IllegalArgumentException("at least one projection is required");
        }
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }

        Set<String> aliases = new HashSet<>();
        for (Projection projection : projections) {
            if (!aliases.add(projection.alias())) {
                throw new IllegalArgumentException(
                    "duplicate projection alias: " + projection.alias()
                );
            }
        }
    }
}
```

`List.copyOf` creates an immutable list from the input, preventing callers from mutating projections after the query is constructed. Duplicate-alias validation prevents one projection from overwriting another's output.

In this example, `where` is required. It can be extended with `Optional<Predicate>` or an `AlwaysTrue` node to represent queries with no filter condition.

## 8. Writing the Interpreter for ValueExpr

The interpreter takes a node and a record, then returns the value of that node on the record.

```java
static Object evalValue(ValueExpr<?> expression, Order row) {
    if (expression instanceof TextField field) {
        return switch (field.column()) {
            case CUSTOMER -> row.customer();
            case STATUS -> row.status();
        };
    }

    if (expression instanceof TextLiteral literal) {
        return literal.value();
    }

    if (expression instanceof LongField field) {
        return switch (field.column()) {
            case ID -> row.id();
            case QUANTITY -> row.quantity();
            case UNIT_PRICE_CENTS -> row.unitPriceCents();
        };
    }

    if (expression instanceof LongLiteral literal) {
        return literal.value();
    }

    if (expression instanceof MultiplyLong multiply) {
        long left = (Long) evalValue(multiply.left(), row);
        long right = (Long) evalValue(multiply.right(), row);
        return Math.multiplyExact(left, right);
    }

    if (expression instanceof AddLong add) {
        long left = (Long) evalValue(add.left(), row);
        long right = (Long) evalValue(add.right(), row);
        return Math.addExact(left, right);
    }

    throw new IllegalArgumentException(
        "unsupported expression: " + expression.getClass().getName()
    );
}
```

The interpreter traverses the tree recursively. For `MultiplyLong`, it evaluates both child nodes and multiplies the results. `Math.multiplyExact` and `Math.addExact` throw `ArithmeticException` on overflow rather than silently wrapping integers.

For simplicity, the method returns `Object` and casts at the call site. A production interpreter might use a visitor, typed evaluator, or bytecode generation to reduce runtime casts and produce better diagnostics.

## 9. Writing the Interpreter for Predicate

Predicates evaluate to a boolean:

```java
static boolean test(Predicate predicate, Order row) {
    if (predicate instanceof EqualsText equals) {
        String left = (String) evalValue(equals.left(), row);
        String right = (String) evalValue(equals.right(), row);
        return Objects.equals(left, right);
    }

    if (predicate instanceof GreaterThan greaterThan) {
        long left = (Long) evalValue(greaterThan.left(), row);
        long right = (Long) evalValue(greaterThan.right(), row);
        return left > right;
    }

    if (predicate instanceof And and) {
        return test(and.left(), row) && test(and.right(), row);
    }

    if (predicate instanceof Or or) {
        return test(or.left(), row) || test(or.right(), row);
    }

    if (predicate instanceof Not not) {
        return !test(not.inner(), row);
    }

    throw new IllegalArgumentException(
        "unsupported predicate: " + predicate.getClass().getName()
    );
}
```

Java's `&&` and `||` short-circuit: the right-hand side is evaluated only when needed. This matters when extending the DSL with functions that may fail or have effects. In this lesson expressions are pure, yet the interpreter preserves familiar short-circuit semantics.

## 10. Writing Projection and the Query Executor

Projection builds a map for each order:

```java
static Map<String, Object> project(QueryPlan plan, Order row) {
    Map<String, Object> values = new LinkedHashMap<>();
    for (Projection projection : plan.projections()) {
        values.put(
            projection.alias(),
            evalValue(projection.expression(), row)
        );
    }
    return Collections.unmodifiableMap(values);
}
```

The executor applies operators in proper semantic order: filter, sort, limit, then project.

```java
static List<Map<String, Object>> execute(QueryPlan plan, List<Order> input) {
    Objects.requireNonNull(plan);
    Objects.requireNonNull(input);

    Stream<Order> rows = input.stream()
        .filter(row -> test(plan.where(), row));

    if (plan.orderBy().isPresent()) {
        OrderBy orderBy = plan.orderBy().orElseThrow();
        Comparator<Order> comparator = Comparator.comparingLong(
            row -> (Long) evalValue(orderBy.key(), row)
        );

        if (orderBy.direction() == Direction.DESC) {
            comparator = comparator.reversed();
        }

        rows = rows.sorted(comparator);
    }

    return rows
        .limit(plan.limit())
        .map(row -> project(plan, row))
        .toList();
}
```

Ordering `sort` before `limit` is necessary to obtain the top-N according to the ordering. Limiting before sorting would yield the top-N of an arbitrary subset determined by source order rather than the top-N of the entire matching set.

`Stream.toList()` was introduced in Java 16 and returns an unmodifiable list. For Java 8–15, replace it with `.collect(Collectors.toList())` and import `java.util.stream.Collectors`.

## 11. Constructing the Query Tree

We create the expression `total = quantity * unitPriceCents`, then reuse that node across filter, projection, and ordering:

```java
ValueExpr<String> paidStatus = new TextLiteral("PAID");
ValueExpr<String> statusField = new TextField(TextColumn.STATUS);

ValueExpr<Long> total = new MultiplyLong(
    new LongField(LongColumn.QUANTITY),
    new LongField(LongColumn.UNIT_PRICE_CENTS)
);

Predicate where = new And(
    new EqualsText(statusField, paidStatus),
    new GreaterThan(total, new LongLiteral(2_000))
);

QueryPlan plan = new QueryPlan(
    where,
    List.of(
        new Projection("orderId", new LongField(LongColumn.ID)),
        new Projection("customer", new TextField(TextColumn.CUSTOMER)),
        new Projection("totalCents", total)
    ),
    Optional.of(new OrderBy(total, Direction.DESC)),
    10
);
```

This snippet does not iterate over `orders`. It only builds descriptive objects. No record has been filtered, multiplied, or sorted yet. We can print `plan` to inspect the record/AST structure without executing the query.

## 12. Sample Data and Expected Results

```java
List<Order> orders = List.of(
    new Order(101, "An",   "PAID",      2, 1_500),
    new Order(102, "Binh", "PENDING",   1,   900),
    new Order(103, "Chi",  "PAID",      5,   800),
    new Order(104, "An",   "PAID",      1, 5_000),
    new Order(105, "Dung", "CANCELLED", 10, 5_000),
    new Order(106, "Hoa",  "PAID",      1, 1_200)
);
```

Computing totals:

| ID | Status | Quantity × Unit price | Total cents | Kept? |
|---:|---|---:|---:|---|
| 101 | PAID | 2 × 1,500 | 3,000 | Yes |
| 102 | PENDING | 1 × 900 | 900 | No: status |
| 103 | PAID | 5 × 800 | 4,000 | Yes |
| 104 | PAID | 1 × 5,000 | 5,000 | Yes |
| 105 | CANCELLED | 10 × 5,000 | 50,000 | No: status |
| 106 | PAID | 1 × 1,200 | 1,200 | No: total |

Result after sorting descending:

```text
{orderId=104, customer=An, totalCents=5000}
{orderId=103, customer=Chi, totalCents=4000}
{orderId=101, customer=An, totalCents=3000}
```

## 13. Complete Program

Combine the sections above into one file. This version compiles directly with JDK 17+:

```java
import java.util.*;
import java.util.stream.Stream;

public class DeclarativeQueryDemo {
    record Order(
        long id,
        String customer,
        String status,
        long quantity,
        long unitPriceCents
    ) {}

    enum TextColumn { CUSTOMER, STATUS }
    enum LongColumn { ID, QUANTITY, UNIT_PRICE_CENTS }
    enum Direction { ASC, DESC }

    sealed interface ValueExpr<T>
        permits TextField, TextLiteral, LongField, LongLiteral,
                MultiplyLong, AddLong {}

    record TextField(TextColumn column) implements ValueExpr<String> {}
    record TextLiteral(String value) implements ValueExpr<String> {}
    record LongField(LongColumn column) implements ValueExpr<Long> {}
    record LongLiteral(long value) implements ValueExpr<Long> {}

    record MultiplyLong(ValueExpr<Long> left, ValueExpr<Long> right)
        implements ValueExpr<Long> {}
    record AddLong(ValueExpr<Long> left, ValueExpr<Long> right)
        implements ValueExpr<Long> {}

    sealed interface Predicate
        permits EqualsText, GreaterThan, And, Or, Not {}

    record EqualsText(ValueExpr<String> left, ValueExpr<String> right)
        implements Predicate {}
    record GreaterThan(ValueExpr<Long> left, ValueExpr<Long> right)
        implements Predicate {}
    record And(Predicate left, Predicate right) implements Predicate {}
    record Or(Predicate left, Predicate right) implements Predicate {}
    record Not(Predicate inner) implements Predicate {}

    record Projection(String alias, ValueExpr<?> expression) {
        Projection {
            Objects.requireNonNull(alias);
            Objects.requireNonNull(expression);
            if (alias.isBlank()) {
                throw new IllegalArgumentException("blank alias");
            }
        }
    }

    record OrderBy(ValueExpr<Long> key, Direction direction) {
        OrderBy {
            Objects.requireNonNull(key);
            Objects.requireNonNull(direction);
        }
    }

    record QueryPlan(
        Predicate where,
        List<Projection> projections,
        Optional<OrderBy> orderBy,
        long limit
    ) {
        QueryPlan {
            Objects.requireNonNull(where);
            projections = List.copyOf(projections);
            orderBy = Objects.requireNonNull(orderBy);
            if (projections.isEmpty()) {
                throw new IllegalArgumentException("no projections");
            }
            if (limit < 0) {
                throw new IllegalArgumentException("negative limit");
            }
            Set<String> aliases = new HashSet<>();
            for (Projection projection : projections) {
                if (!aliases.add(projection.alias())) {
                    throw new IllegalArgumentException("duplicate alias");
                }
            }
        }
    }

    static Object evalValue(ValueExpr<?> expression, Order row) {
        if (expression instanceof TextField field) {
            return switch (field.column()) {
                case CUSTOMER -> row.customer();
                case STATUS -> row.status();
            };
        }
        if (expression instanceof TextLiteral literal) {
            return literal.value();
        }
        if (expression instanceof LongField field) {
            return switch (field.column()) {
                case ID -> row.id();
                case QUANTITY -> row.quantity();
                case UNIT_PRICE_CENTS -> row.unitPriceCents();
            };
        }
        if (expression instanceof LongLiteral literal) {
            return literal.value();
        }
        if (expression instanceof MultiplyLong multiply) {
            long left = (Long) evalValue(multiply.left(), row);
            long right = (Long) evalValue(multiply.right(), row);
            return Math.multiplyExact(left, right);
        }
        if (expression instanceof AddLong add) {
            long left = (Long) evalValue(add.left(), row);
            long right = (Long) evalValue(add.right(), row);
            return Math.addExact(left, right);
        }
        throw new IllegalArgumentException("unsupported expression");
    }

    static boolean test(Predicate predicate, Order row) {
        if (predicate instanceof EqualsText equals) {
            Object left = evalValue(equals.left(), row);
            Object right = evalValue(equals.right(), row);
            return Objects.equals(left, right);
        }
        if (predicate instanceof GreaterThan greaterThan) {
            long left = (Long) evalValue(greaterThan.left(), row);
            long right = (Long) evalValue(greaterThan.right(), row);
            return left > right;
        }
        if (predicate instanceof And and) {
            return test(and.left(), row) && test(and.right(), row);
        }
        if (predicate instanceof Or or) {
            return test(or.left(), row) || test(or.right(), row);
        }
        if (predicate instanceof Not not) {
            return !test(not.inner(), row);
        }
        throw new IllegalArgumentException("unsupported predicate");
    }

    static Map<String, Object> project(QueryPlan plan, Order row) {
        Map<String, Object> values = new LinkedHashMap<>();
        for (Projection projection : plan.projections()) {
            values.put(projection.alias(), evalValue(projection.expression(), row));
        }
        return Collections.unmodifiableMap(values);
    }

    static List<Map<String, Object>> execute(QueryPlan plan, List<Order> input) {
        Stream<Order> rows = input.stream()
            .filter(row -> test(plan.where(), row));

        if (plan.orderBy().isPresent()) {
            OrderBy orderBy = plan.orderBy().orElseThrow();
            Comparator<Order> comparator = Comparator.comparingLong(
                row -> (Long) evalValue(orderBy.key(), row)
            );
            if (orderBy.direction() == Direction.DESC) {
                comparator = comparator.reversed();
            }
            rows = rows.sorted(comparator);
        }

        return rows.limit(plan.limit())
            .map(row -> project(plan, row))
            .toList();
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(101, "An",   "PAID",      2, 1_500),
            new Order(102, "Binh", "PENDING",   1,   900),
            new Order(103, "Chi",  "PAID",      5,   800),
            new Order(104, "An",   "PAID",      1, 5_000),
            new Order(105, "Dung", "CANCELLED", 10, 5_000),
            new Order(106, "Hoa",  "PAID",      1, 1_200)
        );

        ValueExpr<Long> total = new MultiplyLong(
            new LongField(LongColumn.QUANTITY),
            new LongField(LongColumn.UNIT_PRICE_CENTS)
        );

        Predicate where = new And(
            new EqualsText(
                new TextField(TextColumn.STATUS),
                new TextLiteral("PAID")
            ),
            new GreaterThan(total, new LongLiteral(2_000))
        );

        QueryPlan plan = new QueryPlan(
            where,
            List.of(
                new Projection("orderId", new LongField(LongColumn.ID)),
                new Projection("customer", new TextField(TextColumn.CUSTOMER)),
                new Projection("totalCents", total)
            ),
            Optional.of(new OrderBy(total, Direction.DESC)),
            10
        );

        // In AST inspection, the specification is displayed without execution.
        System.out.println("Plan: " + plan);

        List<Map<String, Object>> result = execute(plan, orders);
        result.forEach(System.out::println);

        check(result.size() == 3, "expected three rows");
        check(result.get(0).get("orderId").equals(104L), "first row must be 104");
        check(result.get(1).get("orderId").equals(103L), "second row must be 103");
        check(result.get(2).get("orderId").equals(101L), "third row must be 101");
        check(execute(plan, List.of()).isEmpty(), "empty input must return no rows");

        System.out.println("All checks passed.");
    }
}
```

## 14. Compiling and Running

In the directory containing the file:

```bash
javac --release 17 DeclarativeQueryDemo.java
java DeclarativeQueryDemo
```

Output should show:

```text
{orderId=104, customer=An, totalCents=5000}
{orderId=103, customer=Chi, totalCents=4000}
{orderId=101, customer=An, totalCents=3000}
All checks passed.
```

The `Plan: ...` line displays the nested record structure. It shows that the query is represented as data. Printing the plan does not traverse `orders`; only calling `execute(plan, orders)` invokes the interpreter.

## 15. Tracing a Record Through the Interpreter

Consider order `103`:

```text
Order(103, "Chi", "PAID", 5, 800)
```

The interpreter evaluates:

1. `TextField(STATUS)` returns `PAID`.
2. `EqualsText(PAID, PAID)` returns `true`.
3. `LongField(QUANTITY)` returns `5`.
4. `LongField(UNIT_PRICE_CENTS)` returns `800`.
5. `MultiplyLong(5, 800)` returns `4,000`.
6. `GreaterThan(4,000, 2,000)` returns `true`.
7. `And(true, true)` keeps the record.
8. Ordering uses total `4,000`; projection builds the output map.

For order `102`, the status predicate returns false. Because `And` short-circuits, the total branch is never evaluated. The record is excluded before sorting and projection.

## 16. Testing Layer by Layer

The program already includes several checks in `main`. When expanding, extract them into unit tests to isolate bugs across the AST, interpreter, or executor.

| Group | Case to test | Expected outcome |
|---|---|---|
| Value expression | Read `CUSTOMER`, `STATUS`, `ID` | Returns exact field |
| Arithmetic | Multiply and add numbers | Returns exact value |
| Arithmetic boundary | Overflow with `multiplyExact` | Throws `ArithmeticException` |
| Predicate | Equals, GreaterThan, And, Or, Not | Correct truth value |
| Short-circuit | Left side of AND is false | Right side not evaluated |
| Filter | No matching rows | Empty list |
| Projection | Aliases and computed fields | Correct keys/values |
| Query validation | Duplicate alias, negative limit | Rejected at plan construction |
| Ordering | ASC and DESC | Correct order |
| Limit | Limit 0, 1, and larger than input | Exact row count |
| Input | Empty list | No error, returns empty list |

### 16.1. Testing Arithmetic Boundaries

Overflow can be tested as follows:

```java
try {
    Math.multiplyExact(Long.MAX_VALUE, 2L);
    throw new AssertionError("overflow was expected");
} catch (ArithmeticException expected) {
    // Expected: interpreter must not silently wrap the value.
}
```

### 16.2. Testing Short-Circuiting

In a dedicated test, create a predicate test double or an expression extension with a counter to verify the right side is not evaluated when the left side already determines the result. Do not add counters or side effects to production business ASTs solely for observation; keep instrumentation separate from semantics.

### 16.3. Differential Testing Against an Imperative Reference

Write a small imperative function implementing the same requirement on the sample dataset. Run both approaches and compare outputs according to exact semantics: same rows, same duplicate behavior, and same ordering since this query declares a sort.

## 17. Separating Builder from Interpreter

Currently `main` creates data, builds the AST, and runs the query. In a real application, separate these roles:

- **Model/schema:** defines records and valid fields.
- **AST:** represents expressions and query plans.
- **Builder/parser:** translates API inputs or DSL source into an AST.
- **Validator:** checks types, aliases, fields, and resource limits.
- **Interpreter:** executes the AST against a specific backend.
- **Observer:** records execution IDs, operator metrics, and diagnostics.

This separation lets multiple frontends share one AST, or lets one AST run on multiple backends such as an in-memory interpreter, SQL generator, and distributed executor.

## 18. Limitations of the Current Interpreter

The example is intentionally kept small to focus on structure. It is not yet a full database engine:

- Supports only a single record type `Order`.
- No joins, group-by, or aggregates.
- No schema inference or type coercion.
- Does not support `NULL` under SQL three-valued logic.
- No parameter binding, indexes, or cost-based optimization.
- Sort uses Java Stream memory and may materialize the filtered subset.
- `evalValue` uses `Object` and runtime casts.
- No authorization policy or resource limits yet.
- No cancellation protocol for asynchronous execution yet.

Specifically, the `total` expression is used in filter, sort, and projection, so the interpreter may recompute it for the same row. In the example, the expression is pure and cheap, so this is acceptable. If an expression calls external services or has side effects, it must not be arbitrarily re-evaluated; an effect model and materialization/memoization with explicit cache scope are needed.

## 19. Extension Exercises

Implement each requirement while keeping existing checks passing.

### Exercise 1 — Add LessThan and GreaterOrEqual

Add new predicate nodes and branches in `test`. Write tests for threshold equality and both sides of the threshold.

### Exercise 2 — Add a `createdAt` Field

Add a time type to `Order`, an expression node for time, and a range-filter predicate. Define timezone and `Instant` vs. `LocalDate` explicitly before implementing.

### Exercise 3 — Add Multiple Sort Keys

Replace the single `OrderBy` with `List<Ordering>`. For example, sort by `totalCents DESC`, then `orderId ASC` to tie-break results with equal totals.

### Exercise 4 — Add `IsNull`

Allow nullable fields. Decide predicate semantics when a field is null. If mimicking SQL, distinguish `TRUE`, `FALSE`, and `UNKNOWN` instead of two-valued booleans.

### Exercise 5 — Add Aggregates

Create `GroupBy` and `Sum` nodes. Define accumulator types, overflow policy, and empty-group handling. Never compute a partial average by averaging averages; maintain `(sum, count)` pairs instead.

### Exercise 6 — Pretty-Print the AST

Write a visitor or pretty printer to output an indented tree format:

```text
QueryPlan
  Filter
    And
      EqualsText
        TextField(STATUS)
        TextLiteral(PAID)
      GreaterThan
        MultiplyLong
          LongField(QUANTITY)
          LongField(UNIT_PRICE_CENTS)
        LongLiteral(2000)
  Project
    orderId <- LongField(ID)
    customer <- TextField(CUSTOMER)
    totalCents <- MultiplyLong(...)
  OrderBy(total DESC)
  Limit(10)
```

### Exercise 7 — Write a Simple Optimizer Rule

Recognize `And(p, AlwaysTrue)` and simplify it to `p`. Add an `AlwaysTrue` node, then test that output before and after rewriting matches across many inputs. Apply rewrites only when no observable effect or exception is lost.

### Exercise 8 — Build an SQL Backend

Replace the interpreter with an SQL generator for the existing subset of nodes. Generate SQL with `?` placeholders and a separate bind parameter list; never concatenate user-provided literals directly into SQL text.

### Exercise 9 — Count Operator Metrics

Record input row count, output row count, and duration for filter/sort/project within the same execution. Metrics must not re-run expressions or add new subscriptions.

### Exercise 10 — Run in Parallel

Try splitting input into multiple partitions and running filter/project separately. Determine which operators can merge independently, which require global ordering, and why `limit` cannot simply be applied independently and concatenated arbitrarily.

## 20. Solution Hints for Selected Exercises

### 20.1. Multi-key Ordering

Comparators can be chained with `thenComparing`:

```java
Comparator<Order> comparator = Comparator
    .comparingLong((Order row) -> (Long) evalValue(total, row))
    .reversed()
    .thenComparingLong(Order::id);
```

This is an example for `total DESC, id ASC`. When turning it into an AST node, store the list of orderings instead of an opaque `Comparator` so the planner can inspect and translate it to other backends.

### 20.2. Constant Folding

For `AddLong(LongLiteral(2), LongLiteral(3))`, the optimizer can produce `LongLiteral(5)`. Also test overflow cases; if using `Math.addExact`, the rewrite must preserve overflow semantics.

### 20.3. SQL Generation

The AST `EqualsText(TextField(STATUS), TextLiteral("PAID"))` can generate:

```sql
status = ?
```

with bind list `["PAID"]`. Identifier `status` must come from an enum/schema allowlist; value `PAID` is a bind parameter. Never serialize credentials or sensitive parameters into plan/debug output.

## 21. Design Review

After finishing, answer for yourself:

1. Why does building an AST not execute the query itself?
2. Which errors does `ValueExpr<Long>` catch before runtime?
3. Why does `filter -> sort -> limit -> project` differ from `filter -> limit -> sort -> project`?
4. Which nodes are data structures, and which parts represent engine behavior?
5. If adding `DivideLong`, what must be defined regarding division by zero and numeric types?
6. If an expression with side effects is used in two operators, what must the interpreter change?
7. Why does `NULL` require separate semantics when modeling SQL?
8. Why can't global sorting be replaced by sorting each partition separately and concatenating arbitrarily?
9. How can the same AST run on both an in-memory interpreter and an SQL backend?
10. Which rewrites can be performed safely on pure expressions?

## 22. Completion Checklist

- [ ] Built the AST for fields, literals, arithmetic, and predicates.
- [ ] Built `QueryPlan` with filter, projection, ordering, and limit.
- [ ] Interpreter evaluates each node type accurately.
- [ ] Query returns the exact three orders in descending total order.
- [ ] Empty input returns an empty list.
- [ ] Limit and alias validation work.
- [ ] Overflow is detected rather than silently wrapping.
- [ ] Distinguished inspecting a plan from executing a query.
- [ ] Explained why pure expressions can be recomputed while effectful expressions need dedicated management.
- [ ] Identified next steps for adding type checking, null semantics, an optimizer, and other backends.

This exercise constructed a query as a Java expression tree and used an interpreter to obtain results. The AST stores declarative intent; the interpreter decides how to evaluate each node; the executor combines filter, sort, limit, and projection into a pipeline. By separating these three parts, you can test specifications independently, add an optimizer, or swap backends while preserving the contract. The sample is small enough to run directly yet highlights the components needed before scaling to large datasets or environments with side effects.
