# Operators

In a Domain-Specific Language (DSL), users often need to combine values, compare objects, check conditions, and express transformations concisely. An **operator** is a symbol or keyword denoting an operation or relation applied to one or more **operands** to produce a result or determine behavior.

For example, in the expression `tong_tien >= 500000 VND`, the operator `>=` compares two monetary values and returns a logical result. In `so_luong * don_gia`, the operator `*` multiplies two operands. In `trang_thai IN {MOI_TAO, DA_XAC_NHAN}`, the operator `IN` checks whether a value belongs to the specified set.

Operators belong to the lexicon and syntax of a DSL, yet their meaning must be defined in the language's semantics. The same symbol can carry different meanings across DSLs. For instance, `+` can add numbers, add money of the same currency, concatenate strings, or join lists. Therefore, designing operators is not just picking easy-to-type symbols; it must also define operand types, result types, evaluation order, precedence, associativity, error cases, and domain bounds.

## 1. Operators and Operands

An operator expression typically has three parts: the operator, the operands, and the result. Operands are the values or expressions on which the operator acts. The result is the value produced according to the defined semantics.

Example:

```text
gia_tri_don_hang + phi_van_chuyen
       ^          ^          ^
    operand    operator   operand
```

The expression above uses two operands and one operator. Each operand can be a constant literal, a variable, a domain property, a function call, or a nested expression.

### 1.1. Arity (number of operands)

Operators are classified by the number of operands they take:

- **Unary operator:** takes one operand, e.g., `-x` or `NOT dieu_kien`.
- **Binary operator:** takes two operands, e.g., `a + b`, `x >= y`, or `A AND B`.
- **Ternary operator:** takes three components, typically used for conditional selection, e.g., `dieu_kien ? gia_tri_dung : gia_tri_sai`.
- **N-ary operator:** some DSLs have operators or syntactic constructs taking more than three components, such as checking whether a value lies in a list.

Operand count affects how the parser recognizes an expression and how the runtime evaluates it. A keyword can be used in multiple forms if the grammar specifies it clearly, though you should avoid making roles hard for readers to tell apart.

### 1.2. Operator fixity (position)

Operators can appear before, between, or after operands:

| Form | Example | Characteristics |
|---|---|---|
| Prefix | `-so_du`, `NOT hop_le` | Operator precedes the operand |
| Infix | `gia_tri + phi`, `a >= b` | Operator sits between operands |
| Postfix | `gia_tri!`, `doi_tuong?` | Operator follows the operand |

DSLs typically use infix notation for arithmetic and comparisons because it resembles mathematical notation. Prefix form suits logical negation or unary minus. Postfix form is less common and should only be used with clear conventions.

### 1.3. How operators differ from functions and keywords

Operators, functions, and keywords can all express operations, yet differ in usage:

- Operators typically appear inside expressions with defined positions and precedence, e.g., `a + b`.
- Functions usually have a name and parameter list, e.g., `tinh_phi(a, b)`.
- Keywords usually define language structure or control flow, e.g., `IF`, `THEN`, `RULE`.

The boundary is not absolute. `IN` can be designed as an infix operator or as a function `contains(collection, value)`. What matters is that the form is consistent, readable, and semantically documented.

## 2. Common Operator Categories

A DSL can support many operator categories, but should include only those required for the domain's tasks. A policy DSL may need arithmetic, comparison, and logic; a query DSL may need set, string, and membership operators; a scheduling DSL may need time and interval operators.

### 2.1. Arithmetic operators

Arithmetic operators compute over numeric values or compatible quantity types.

| Operator | Name | Example | Meaning |
|---|---|---|---|
| `+` | Addition | `a + b` | Sum of two values |
| `-` | Subtraction | `a - b` | Difference of two values |
| `*` | Multiplication | `a * b` | Product of two values |
| `/` | Division | `a / b` | Quotient of division |
| `%` | Modulo | `a % b` | Remainder of integer or supported-type division |
| `-x` | Negation | `-so_du` | Additive inverse of a numeric value |
| `+x` | Unary plus | `+so_luong` | Indicates positive sign or preserves value |

Example in a fee-calculation DSL:

```text
tong_phi = phi_co_ban + so_km * phi_moi_km
```

If `phi_co_ban` and `phi_moi_km` have monetary types while `so_km` is a scalar number, the runtime must define multiplication between distance and rate per kilometer. Do not allow every arithmetic operation merely because values can be coerced to numbers.

Issues to specify:

- Does division by zero raise an error or produce a special value?
- Does integer division floor, truncate toward zero, or return a decimal?
- How does `%` behave with negative numbers?
- Does overflow report an error or saturate at type bounds?
- With what precision and rounding rules are decimals stored?
- How are quantity types with units combined?

### 2.2. Comparison operators

Comparison operators determine relationships between two values and usually return a Boolean (`true` or `false`).

| Operator | Meaning | Example |
|---|---|---|
| `==` | Equal | `trang_thai == DA_GIAO` |
| `!=` | Not equal | `ma_khu_vuc != null` |
| `>` | Greater than | `tong_tien > 500000 VND` |
| `<` | Less than | `tuoi < 18` |
| `>=` | Greater than or equal | `so_luong >= 1` |
| `<=` | Less than or equal | `khoang_cach <= 10 km` |

Comparison semantics depend on type. Numbers are compared numerically; strings can be compared lexicographically if supported by the DSL; dates/times are compared chronologically; enum statuses normally support only equality and inequality.

Example:

```text
neu tong_tien >= 500000 VND {
    mien_phi_giao_hang()
}
```

The `>=` operator includes the exact threshold. Using `>` would exclude an order valued at exactly `500,000 VND`. This difference is often critical in business rules.

Not every type has a natural order. Comparing two status codes like `MOI_TAO` and `DA_GIAO` with `>` should be disallowed unless the domain explicitly defines an ordering.

### 2.3. Logical operators

Logical operators combine or negate Boolean conditions.

| Operator | Name | Example | Meaning |
|---|---|---|---|
| `AND` | And | `co_hang AND da_thanh_toan` | True when both conditions are true |
| `OR` | Or | `khach_vip OR co_ma_uu_dai` | True when at least one condition is true |
| `NOT` | Not | `NOT da_huy` | Inverts the logical value |
| `XOR` | Exclusive or | `A XOR B` | True when exactly one condition is true |

Example:

```text
co_the_giao = da_thanh_toan AND co_hang AND NOT dia_chi_bi_chan
```

`AND`, `OR`, and `NOT` are the operators typically needed in rule DSLs. `XOR` is less common; if included, explain it clearly so users do not confuse it with ordinary `OR`.

Some DSLs use `&&`, `||`, and `!` instead of keywords. Keywords are often easier for domain experts to read, while short symbols may be familiar to programmers. Choose based on the target audience.

### 2.4. Assignment operators

Assignment operators store a value into a mutable variable or property.

| Operator | Example | Meaning |
|---|---|---|
| `=` | `phi = 30000` | Assign value |
| `+=` | `tong += phu_phi` | Add and reassign |
| `-=` | `so_du -= so_tien` | Subtract and reassign |
| `*=` | `so_luong *= he_so` | Multiply and reassign |
| `/=` | `tong /= so_phan` | Divide and reassign |

Not every DSL needs assignment. Declarative DSLs typically describe desired states or relationships without requiring sequential variable mutation. In such DSLs, `=` may signify property declaration or constraint definition rather than state updates.

Example of two uses with different meanings:

```text
# Assignment in an imperative language
tong_phi = phi_co_ban + phu_phi

# Property declaration in a configuration DSL
may_chu {
    so_cpu = 4
}
```

The specification must clarify whether `=` means assignment, definition, or equality comparison in each context. Avoid overloading the same symbol with multiple meanings that are hard for the parser and readers to tell apart.

### 2.5. Membership operators

Membership operators check whether a value belongs to a set, list, range, or group of values.

Example:

```text
trang_thai IN {MOI_TAO, DA_XAC_NHAN, DANG_GIAO}
ma_vung NOT IN danh_sach_vung_cam
ngay_giao IN khoang_ngay_hieu_luc
```

A DSL may use `IN`, `NOT IN`, `CONTAINS`, `HAS`, or other syntax. Clearly define the operand order: `x IN danh_sach` and `danh_sach CONTAINS x` express the same meaning but place operands in opposite positions.

For sets, define element equality, duplicate handling, and empty-collection behavior.

### 2.6. String operators

Text-processing DSLs may support operations such as:

- String concatenation.
- Substring containment checks.
- Prefix/suffix checks.
- Pattern matching.
- Case-insensitive comparison.

Example:

```text
ten_khach_hang STARTS_WITH "Nguyen"
email CONTAINS "@example.com"
ma_don MATCHES "DH-[0-9]+"
```

String operators must specify Unicode normalization, case sensitivity, Vietnamese diacritics, whitespace, and pattern-matching rules. If `MATCHES` uses regular expressions, define the regex dialect and execution limits to prevent patterns from consuming excessive resources.

### 2.7. Set and list operators

A data DSL may need operations such as union, intersection, difference, list concatenation, or subset checks.

Example:

```text
vung_ap_dung = vung_noi_thanh UNION vung_ngoai_thanh
nhom_duoc_phep = nhom_a INTERSECT nhom_b
```

These operators often have different semantics depending on the collection type. Lists are ordered and allow duplicates; sets are typically unordered and deduplicated. The runtime must preserve exact data-type semantics rather than applying a vague generic operation.

### 2.8. Null and optional-value operators

In domain data, a property may have no value yet. A DSL may provide operators to test or handle missing values:

| Illustrative form | Meaning |
|---|---|
| `x == null` | Check for null value |
| `x != null` | Check for non-null value |
| `x ?? fallback` | Use fallback value when `x` is absent |
| `x?.field` | Safe property access when `x` may be null |
| `x IS PRESENT` | Domain syntax checking value presence |

Example:

```text
nguoi_nhan = don_hang.nguoi_nhan ?? don_hang.nguoi_mua
ten_khu_vuc = dia_chi?.khu_vuc?.ten
```

The symbols above are only examples; a DSL does not have to support all of them. Distinguish `null` values, unknown values, nonexistent fields, and inapplicable fields. Conflating them can yield unexpected expression results.

### 2.9. Range and interval operators

Temporal, scheduling, or data DSLs may need to represent value intervals:

```text
ngay IN 2026-01-01..2026-01-31
gia_tri IN [100000, 500000)
```

Interval notation must state whether endpoints are inclusive. `[a, b]` typically includes both ends; `[a, b)` includes the left end and excludes the right; `(a, b)` excludes both. If using `..`, state clearly whether it denotes a closed interval, half-open interval, or depends on context.

### 2.10. Domain-specific operators

A DSL can provide operators with direct meaning in its domain. Examples:

| Domain | Illustrative operators | Meaning |
|---|---|---|
| Scheduling and time | `BEFORE`, `AFTER`, `OVERLAPS` | Compare instants or time intervals |
| Geography | `WITHIN`, `NEAR`, `INTERSECTS` | Check locations or geographic regions |
| Workflows | `TRANSITIONS_TO`, `PRECEDES` | Relationships between states or steps |
| Authorization | `HAS_ROLE`, `CAN` | Check roles or capabilities |
| Finance | `IN_CURRENCY`, `CONVERTS_TO` | Check or convert currencies |
| Queries | `CONTAINS`, `STARTS_WITH`, `MATCHES` | Filter data by content |

Example:

```text
lich_hen OVERLAPS khoang_bao_tri
diem_giao WITHIN khu_vuc_phuc_vu
don_hang TRANSITIONS_TO DA_GIAO
nguoi_dung HAS_ROLE QUAN_LY
```

Domain operators keep a DSL closer to expert thinking. However, each operator needs a precise definition, operand types, result type, and handling for incomplete data.

## 3. Operand Types and Result Types

An operator is not just a symbol; it has a type contract. That contract specifies which types are allowed on either side and what type is returned.

Examples:

| Operator | Operand types | Result type |
|---|---|---|
| Arithmetic `+` | Number, Number | Number |
| String `+` | String, String | String |
| `>=` | Two values of the same ordered type | Boolean |
| `AND` | Boolean, Boolean | Boolean |
| `IN` | Value `T`, `Collection<T>` | Boolean |
| `??` | `Optional<T>`, `T` | `T` |
| `BEFORE` | `DateTime`, `DateTime` | Boolean |

These are illustrative contracts. The DSL specification must define actual types and conversion rules.

### 3.1. Static type checking

If the DSL has a static type system, the compiler can detect invalid operations before execution.

Example:

```text
"500000" >= 500000 VND
```

If the left operand is a string and the right operand is currency, the compiler should report a type error instead of implicitly converting the string to a number. Implicit conversions cause surprises and depend on formatting.

### 3.2. Dynamic type checking

A dynamically typed DSL can check types at runtime. Expressions then fail only if actual data is incompatible.

For example, a `gia_tri` field read from input data might contain either a number or a string depending on the record. The runtime must report a clear error when performing an invalid comparison.

### 3.3. Implicit type conversions

Some DSLs permit automatic conversions, such as integers to decimals. Specify the allowed conversion list, priority order, and potential precision loss.

Converting strings to numbers or one currency to another should generally be explicit because it can fail or require exchange-rate data.

### 3.4. Domain types and units of measure

Domain types prevent operations that appear arithmetically valid yet are semantically wrong.

Examples:

- `Money + Money` is valid only if currencies match or explicit conversion rules exist.
- `Distance / Time` can yield a speed type.
- `Weight + Weight` is valid if units match or are normalized.
- `Date + Duration` can produce a new point in time.
- `Date - Date` can produce a duration.

A DSL with a strong unit system prevents errors like adding 5 kilometers to 3 kilograms even though both may be stored as numbers.

## 4. Operator Precedence and Associativity

When an expression contains multiple operators, the DSL must specify the order of grouping. Two key concepts are **precedence** and **associativity**.

### 4.1. Precedence

Precedence determines which operator binds tighter when parentheses are absent.

Example:

```text
2 + 3 * 4
```

If `*` has higher precedence than `+`, the expression is interpreted as:

```text
2 + (3 * 4) = 14
```

If two operators have the same precedence, associativity determines how operands are grouped.

### 4.2. Associativity

Associativity specifies how operators of equal precedence are grouped:

- **Left-associative:** `a - b - c` is grouped as `(a - b) - c`.
- **Right-associative:** `a = b = c` may be grouped as `a = (b = c)` if permitted by the DSL.
- **Non-associative:** chaining is disallowed, such as `a < b < c`, unless the language explicitly defines chained comparisons.

Do not assume every operator is left-associative. Exponentiation is right-associative in some languages; chained comparisons may be forbidden to prevent ambiguity.

### 4.3. Illustrative precedence table

The following table is only a reference configuration for an expression DSL. Specific DSLs may use a different order.

| Level | Operator group | Examples | Common associativity |
|---:|---|---|---|
| 1 | Property access, function call | `don_hang.tong_tien`, `f(x)` | Left |
| 2 | Unary | `-x`, `NOT A` | Right |
| 3 | Multiplication, division, modulo | `*`, `/`, `%` | Left |
| 4 | Addition, subtraction | `+`, `-` | Left |
| 5 | Range | `..` | Per specification |
| 6 | Comparison, membership | `==`, `<`, `IN` | Usually non-associative |
| 7 | AND | `AND` | Left |
| 8 | OR, XOR | `OR`, `XOR` | Left |
| 9 | Conditional | `? :` | Usually right |
| 10 | Assignment | `=`, `+=` | Usually right |

### 4.4. Using parentheses to clarify intent

Parentheses let authors control expression grouping explicitly:

```text
(gia_hang + phi_dong_goi) * he_so_thue
```

Even when a DSL has a clear precedence table, encourage parentheses in long or multi-condition expressions. This helps readers understand intent faster and reduces bugs during edits.

### 4.5. The precedence table is part of the specification

The parser and runtime must follow the same precedence table. If the parser groups expressions in one order while an evaluator acts in another, results will be inconsistent.

Include canonical examples for each level and for adjacent operator pairs. Changing precedence must be treated as a semantic change capable of breaking existing programs.

## 5. Evaluation Order and Short-Circuiting

Precedence tells how an expression is grouped; evaluation order tells which operand is computed first. These two concepts are related but distinct.

### 5.1. Operand evaluation order

In `f() + g()`, the runtime must specify whether `f()` or `g()` is called first. If both functions are pure and error-free, order may not affect the result. If functions have side effects, order can alter system state.

A DSL may mandate left-to-right evaluation for predictability. If optimizations or parallel execution are permitted, specify the bounds of allowed reorderings.

### 5.2. Short-circuit evaluation

Logical operators `AND` and `OR` can often stop evaluating early:

- `A AND B`: if `A` is false, the result is guaranteed false so `B` need not be evaluated.
- `A OR B`: if `A` is true, the result is guaranteed true so `B` need not be evaluated.

Example:

```text
nguoi_dung != null AND nguoi_dung.co_quyen("DUYET")
```

If the left side is false and the DSL defines `AND` as short-circuiting, the runtime does not call `co_quyen` on a null object.

### 5.3. Side effects and short-circuiting

Suppose `ghi_nhat_ky()` has a side effect:

```text
da_huy AND ghi_nhat_ky()
```

If `da_huy` is false, short-circuiting prevents `ghi_nhat_ky()` from running. Authors must understand this. Ideally, logical operators should be used with pure expressions; side effects belong in separate statements to avoid unpredictable behavior.

### 5.4. Unknown values in three-valued logic

Some query or rule DSLs require three logical values: `true`, `false`, and `unknown`. This arises when data is missing or a condition cannot be determined.

For example, if `ngay_giao` is missing, `ngay_giao < hom_nay` may yield `unknown` instead of `false`. When combined with `AND`/`OR`, the DSL must define the corresponding truth table.

If using two-valued logic, the DSL must specify clearly how missing data maps to `true`, `false`, or an error. Do not let individual functions handle `null` inconsistently.

## 6. Domain Operators and Operator Overloading

A DSL can define the same symbol to operate on multiple data types. This technique is called **operator overloading**.

### 6.1. Controlled overloading

For example, `+` can be defined for:

```text
3 + 4                         # numeric addition
"xin " + "chao"               # string concatenation if permitted by the DSL
100000 VND + 20000 VND        # monetary addition in the same currency
```

Each case requires its own type contract. Do not allow `+` between arbitrary types merely because some output can be produced.

### 6.2. When to create a domain operator

Domain operators are useful when a relation occurs frequently and has stable meaning in the field. For example, `OVERLAPS` in scheduling can be clearer than an expression combining several date-time comparisons.

Prefer functions over operators when an operation takes many parameters, has multiple steps, or involves complex side effects. For example, `tinh_phi_van_chuyen(don_hang, bang_gia, khu_vuc)` is easier to understand as a function.

### 6.3. Avoid surprising overloads

Do not assign vastly different meanings to the same symbol across types. If `+` adds money in one case yet merges lists under unpredictable rules in another, users must learn many exceptions.

If two operations have distinct domain meanings, separate keywords or functions are usually clearer.

### 6.4. Overloading and type resolution

When multiple operator versions exist, the compiler must select the matching version based on operand types. If multiple candidates match equally well, the language needs clear tie-breaking rules or an ambiguity error.

Do not silently pick an operation based on unclear coercions. For instance, `Money + Number` can have multiple interpretations: adding currency units, adding minor units, or adding a ratio. The DSL should require explicit units.

## 7. Operators and Declarative Semantics

In a declarative DSL, an expression typically describes a relationship or condition the system must satisfy, not necessarily sequential computation steps.

Example:

```text
may_chu.cpu >= 4
don_hang.trang_thai IN {DA_THANH_TOAN, DANG_GIAO}
lich_bao_tri OVERLAPS lich_trien_khai
```

These expressions can serve as constraints, filters, or selection criteria. The runtime can translate them into queries, validators, or execution plans.

### 7.1. Conditional expressions

Conditional expressions usually produce a Boolean or three-valued logic type. They appear in `IF`, `WHEN`, `WHERE`, `ASSERT`, or similar constructs.

### 7.2. Constraint expressions

Constraints describe conditions that must always hold in a valid model:

```text
assert don_hang.tong_tien >= 0 VND
assert ngay_ket_thuc >= ngay_bat_dau
```

The runtime or validator checks constraints and reports errors when data violates them.

### 7.3. Query expressions

Comparison, membership, and string operators can filter datasets:

```text
where don_hang.trang_thai == DA_GIAO
  AND don_hang.tong_tien >= 500000 VND
```

If the DSL translates expressions to SQL or another query engine, ensure semantic equivalence on both sides, especially for nulls, string collations, decimals, and timezones.

## 8. Designing Operator Syntax

Operators are one of the most visible parts of a DSL. Syntax should balance familiarity, readability, and precision.

### 8.1. Symbols vs. keywords

Symbols like `+`, `>=`, `&&` are concise and familiar to programmers. Keywords like `AND`, `IN`, `BEFORE` can be easier for domain experts to read and rely less on special characters.

| Criterion | Symbols | Keywords |
|---|---|---|
| Brevity | Usually short | Can be longer |
| Readability | Familiar to coders | Close to descriptive prose |
| Keyboard support | Some symbols are hard to type on different layouts | Easy to type using standard alphabets |
| Parsing | Must handle characters and symbol combinations | Must recognize keywords and word boundaries |
| Domain extension | Limited pool of memorable symbols | Can be named after business concepts |

You do not need to pick a single style for the entire DSL. You can use symbols for arithmetic and keywords for domain relations, as long as usage is consistent.

### 8.2. Function syntax vs. infix syntax

The same check can be written in multiple ways:

```text
gia_tri IN tap_hop
contains(tap_hop, gia_tri)
tap_hop.contains(gia_tri)
```

Infix syntax reads naturally. Function syntax scales easily with extra parameters or options. Method syntax fits DSLs embedded in object-oriented host languages.

### 8.3. Avoid overloaded symbols with conflicting expectations

If a symbol already carries a common meaning, assigning a brand-new meaning can confuse users. For example, `!` usually indicates negation or a special effect depending on the language. If a DSL uses `!` to mark a mandatory state, consider the risk of misinterpretation.

### 8.4. Reserved keywords and identifiers

If `IN`, `AND`, or `BEFORE` are keywords, specify whether they can be used as variable names. The parser must also handle casing consistently.

For example, a DSL can treat keywords case-insensitively while keeping field names case-sensitive, or require all keywords to be lowercase. Document this rule explicitly.

## 9. Operators in Embedded vs. Standalone DSLs

How a DSL is implemented affects how operators can be defined.

### 9.1. Standalone DSLs

Standalone DSLs have their own parser and grammar, giving the design team control over symbols, precedence, associativity, and error handling. In return, the team must build the lexer, parser, documentation, and tooling.

### 9.2. Embedded DSLs

Embedded DSLs rely on the host language's syntax. For instance, a DSL in Java might use methods like `and()`, `or()`, or `greaterThan()` to express operations because Java does not let libraries define custom operators.

A DSL embedded in Kotlin or Scala can leverage some host-language syntactic features, yet remains constrained by that language's rules. Do not assume every host language permits arbitrary operator definitions.

### 9.3. Precedence inherited from the host language

Embedded DSLs generally inherit the host language's precedence and associativity. If that makes expressions confusing, use clearly named functions or methods instead of forcing syntax that mimics a standalone language.

## 10. Parsing Operator Expressions

The parser must convert an operator sequence into an expression structure obeying grammar and precedence.

### 10.1. Expression syntax trees

Example:

```text
a + b * c
```

If multiplication has higher precedence than addition, the AST has the shape:

```text
        (+)
       /   \
      a    (*)
          /   \
         b     c
```

The AST lets the runtime evaluate according to the parsed structure rather than re-guessing from raw text.

### 10.2. Recursive descent and precedence climbing

Parsers can use several techniques to handle expressions:

- **Recursive descent:** each grammar level can be implemented as a dedicated parsing function.
- **Precedence climbing:** uses precedence levels to parse infix operators in order.
- **Pratt parser:** uses binding power or prefix/infix parselets to handle many expression forms flexibly.
- **Shunting-yard:** converts infix expressions into postfix form or expression trees using an operator stack.

The choice depends on grammar complexity, extensibility, and parser tooling.

### 10.3. Distinguishing unary minus from subtraction

The `-` character can be a unary operator in `-x` or a binary operator in `a - b`. The lexer usually emits the same token; the parser determines its role from syntactic position.

For example, `a * -b` must be parsed as multiplication between `a` and the negation of `b`. The grammar must allow unary operators in appropriate positions.

### 10.4. Chained comparisons and range syntax

Some DSLs allow `a < b < c`. This syntax can be interpreted as `(a < b) AND (b < c)` or `(a < b) < c`, which differ completely in type and semantics.

If supporting chained comparisons, the specification must state whether the middle operand is evaluated once or twice. If unnecessary, forbid that syntax and require users to write `a < b AND b < c`.

## 11. Operator Errors and Diagnostics

Operators can cause errors during parsing, type checking, or runtime execution.

| Error | Example | Appropriate handling |
|---|---|---|
| Missing operand | `a +` | Report syntax error at the operator's location |
| Wrong operand count | `NOT a b` | Report invalid structure |
| Type incompatibility | `Money + Date` | Report type error and state expected types |
| Division by zero | `tong / 0` | Report runtime error or apply defined arithmetic rule |
| Unsupported comparison | `trang_thai > DA_GIAO` | Report that the status type has no ordering |
| Missing value | `null >= 10` | Apply null semantics or report error |
| Unknown operator | `a %% b` | Report unsupported symbol |
| Ambiguous expression | `a < b < c` | Report disallowed syntax or explain rule |

Error messages should point out location, operator, actual operand types, and accepted types. Example:

```text
DSL-E-OPERATOR-012: Operator '+' does not support Money and Distance.
At: policy.dsl, line 6, column 18
Received: Money + Distance
Hint: Check the units of both operands.
```

## 12. Testing Operator Semantics

Operators form the foundation of expressions and must be tested with deterministic cases.

### 12.1. Testing per operator

For each operator, verify:

- Every supported operand type.
- Correct result and result type.
- Boundary and special values.
- Incompatible type cases.
- Behavior with `null` or `unknown`, if applicable.
- Errors and error messages.

### 12.2. Testing precedence and associativity

Create expressions with multiple adjacent operators and compare parsed results against expected ASTs. Examples:

```text
2 + 3 * 4
(2 + 3) * 4
10 - 3 - 2
NOT A AND B
A OR B AND C
```

These cases test precedence, parentheses, and associativity.

### 12.3. Testing short-circuiting

Place a function that throws an error or counts calls on the right-hand side:

```text
FALSE AND ham_co_loi()
TRUE OR ham_co_loi()
```

If the DSL defines short-circuiting, the function must not be invoked in either case. This confirms evaluation order and prevents unwanted side effects.

### 12.4. Testing domain types and units

Test valid operations like `5 km + 300 m` if the DSL supports unit conversion, as well as invalid operations like `5 km + 2 kg`. Test matching units, mismatched units, and missing units.

### 12.5. Compatibility testing

When changing precedence or operator overloads, re-run the legacy benchmark suite. A minor parser tweak can alter ASTs and change the outcome of many rules.

## 13. Principles for Designing DSL Operators

A good operator set supports how domain users think and maintains consistent semantics.

### 13.1. Provide only necessary operators

Do not copy every operator from a general-purpose programming language. If a DSL only expresses policies, bitwise operators, pointers, or complex assignments are probably unnecessary.

### 13.2. Prioritize clear meaning

Operators should have names or symbols intuitive to target users. A longer but clear keyword can outperform a short yet confusing symbol.

### 13.3. Keep type contracts strict

Permit only domain-meaningful operations. Types like `Money`, `Duration`, `Distance`, `DateTime`, and `Status` should have dedicated rules instead of collapsing into generic numbers or strings.

### 13.4. Define order and edge cases explicitly

Precedence, associativity, evaluation order, short-circuiting, `null`, and error behavior must follow unified rules. Do not leave handling to runtime discretion.

### 13.5. Avoid excessive overloading

Use overloading only when operations share an intuitive semantic relationship. If actions differ in nature, use distinct functions or keywords.

### 13.6. Consider users and input environments

If users are not programmers, keywords like `AND`, `BEFORE`, or `WITHIN` can be clearer than symbol combinations. If the DSL is embedded in a host language, respect that language's syntactic boundaries.

### 13.7. Maintain compatibility across changes

Adding new operators is usually low risk if it does not alter how existing expressions parse. Changing precedence, associativity, or the meaning of existing operators can be a breaking change. Version the language and provide migration guidance.

## 14. Comprehensive Example: Operators in a Shipping Policy DSL

Suppose a DSL needs to express free-shipping conditions, applicable regions, and weight limits.

```text
chinh_sach giao_hang_tieu_chuan {
    dieu_kien_mien_phi =
        tong_tien_sau_giam >= 500000 VND
        AND khach_hang.hang_thanh_vien IN {VANG, KIM_CUONG}

    dieu_kien_khu_vuc =
        dia_chi.khu_vuc WITHIN khu_vuc_noi_thanh
        OR dia_chi.khu_vuc IN khu_vuc_uu_tien

    dieu_kien_hop_le =
        khoi_luong > 0 kg
        AND khoi_luong <= 20 kg
        AND trang_thai_don_hang != DA_HUY

    phi_co_ban = 30000 VND
    phi_theo_km = khoang_cach * 5000 VND/km
}
```

This example uses several operator groups:

- `>=`, `>`, `<=`, `!=` are comparison operators.
- `AND`, `OR` are logical operators.
- `IN` checks set membership.
- `WITHIN` is a geographic domain operator.
- `*` combines distance with unit rate to produce a monetary value.
- `=` declares a value or expression in this DSL's hypothetical syntax.

To make the program executable, the specification must clarify which region type `WITHIN` accepts, whether `IN` compares codes or objects, how `Distance * Money/Distance` yields `Money`, and whether `=` denotes declaration or assignment. It must also specify how logical expressions evaluate when membership or address data is missing.

## 15. Common Mistakes

### 15.1. Picking symbols without defining semantics

Having `+`, `-`, `AND`, or `IN` is not enough. You must specify operand types, results, edge cases, and errors.

### 15.2. Failing to publish precedence

Users may group expressions differently from the parser. Precedence tables and examples belong in the specification.

### 15.3. Using one symbol for unpredictable meanings

Uncontrolled overloading makes expressions hard to follow. Share a symbol only when operations have a natural relationship.

### 15.4. Ignoring domain data types

Coercing every value into a number or string strips unit and semantic info. Domain types catch invalid operations early.

### 15.5. Leaving null behavior undefined

Expressions with missing values can yield surprising results. Choose two-valued logic, three-valued logic, or an error policy and apply it consistently.

### 15.6. Putting side effects inside logical expressions

Short-circuiting may skip evaluating an operand. Functions with side effects inside expressions produce unpredictable behavior; separate actions from conditions.

### 15.7. Changing precedence without checking legacy programs

Changing the precedence table can alter ASTs and outputs. Treat it as a semantic change, run compatibility tests, and version when needed.

## 16. Key Terms to Remember

| Term | Meaning |
|---|---|
| Operator | Symbol or keyword denoting an operation or relation |
| Operand | Value or expression acted upon by an operator |
| Unary operator | Operator taking one operand |
| Binary operator | Operator taking two operands |
| Ternary operator | Operator taking three components |
| Prefix / Infix / Postfix | Operator placed before / between / after operands |
| Precedence | Priority ordering among operators |
| Associativity | Grouping rule for operators at the same precedence level |
| Short-circuit evaluation | Logical evaluation stopping early once the result is determined |
| Operator overloading | Using the same operator across multiple operand types with dedicated semantics |
| Type checking | Validating operand types and result types |
| Side effect | Observable effect beyond the returned value |
| Null / Unknown | Absent or undetermined value, depending on DSL semantics |
| Domain-specific operator | Operator expressing a domain-specialized relation or operation |

Operators are small components with broad influence over how users read and write a DSL. A well-designed operator set provides intuitive symbols, clear type contracts, consistent precedence and evaluation order, and faithfully reflects meaningful domain operations. When these aspects are thoroughly specified and tested, DSL expressions become readable, predictable, and reliably executed by the runtime.
