# Expressions, Operators, Evaluation Order, and Assignment

> **Chapter:** Programming Foundations  
> **Focus:** How programs produce values using expressions, combine operators, determine evaluation order, and update state via assignment. Main examples use Python 3; when switching to another language, verify that language's rules.

Suppose a library has 3 books, each priced at 120,000 VND, with a 10% discount when buying enough copies. An expression can compute the amount; a condition can decide whether the discount applies; an assignment can store the new value in the variable `tong_tien`.

```python
so_luong = 3
don_gia = 120_000
duoc_giam = so_luong >= 3

tam_tinh = so_luong * don_gia
tong_tien = tam_tinh * 0.9 if duoc_giam else tam_tinh

assert tam_tinh == 360_000
assert tong_tien == 324_000.0
```

This short snippet contains several foundational ideas:

- `so_luong * don_gia` is an **expression** producing a value.
- `*` and `>=` are **operators** performing arithmetic or comparison.
- `so_luong >= 3` produces a logical value used to choose a branch.
- `a if dieu_kien else b` is a **conditional expression**.
- `tong_tien = ...` is an **assignment statement**, binding a variable name to an expression's result.
- `0.9` is a floating-point number: suitable for explaining syntax, though exact monetary calculations should usually use **the smallest integer unit** or a decimal type with an explicit rounding policy.

A small change such as dropping parentheses, changing `=` to `==`, or updating a variable at the wrong time can cause a program to produce an entirely different result. This lesson builds a systematic way to read, write, and verify those operations.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **values**, **variables**, **expressions**, **operators**, and **statements**.
2. Identify data types and semantics of arithmetic, comparison, logical, bitwise, assignment, and membership operators.
3. Read expressions using **precedence** and **associativity** rather than guessing from left-to-right appearance.
4. Distinguish **operator grouping** from **the actual evaluation order of operands**, especially when functions have side effects.
5. Explain how assignment changes the variable-name environment, and distinguish **rebinding a name** from **mutating a mutable object**.
6. Safely use augmented assignment, multiple-variable assignment, swapping, and assignment expressions.
7. Analyze short-circuiting, floating-point numbers, floor division, missing values, boundary conditions, and common pitfalls.
8. Apply expressions and assignments to specify invariants in loops, data processing, and real-world applications.

## 2. Values, Variable Names, Expressions, and Statements

### 2.1. Values and Data Types

A **value** is data that a program can manipulate, for example:

| Python value | Type | Illustrative meaning |
| --- | --- | --- |
| `42` | `int` | Integer. |
| `3.5` | `float` | Floating-point number. |
| `True`, `False` | `bool` | Logical value. |
| `"BK-127"` | `str` | Book code as a string. |
| `[1, 2, 3]` | `list` | Mutable sequence of elements. |
| `(1, 2, 3)` | `tuple` | Tuple of values, an immutable structure. |
| `{"BK-127": 3}` | `dict` | Mapping from keys to values. |
| `None` | `NoneType` | Absence of a value by API convention. |

A variable in Python is a **name referencing an object** under language semantics, not necessarily a memory cell directly holding the entire value as in a simple machine model.

```python
so_ban = 3
ma_sach = "BK-127"
hop_le = so_ban >= 0

assert isinstance(so_ban, int)
assert isinstance(ma_sach, str)
assert hop_le is True
```

The names `so_ban`, `ma_sach`, and `hop_le` help the program use values according to **domain meaning**. Good names make expressions easier to read, but **variable names do not automatically validate business data**.

### 2.2. What Is an Expression?

An **expression** is a language construct evaluated to produce a value (and sometimes also side effects). For example:

```python
2 + 3                       # Value 5
so_ban * 2                  # Value 6 if so_ban = 3
so_ban > 0                  # True
len(ma_sach)                # 6 for "BK-127"
"BK" in ma_sach             # True
[x * x for x in (1, 2, 3)]  # [1, 4, 9]
```

Components of an expression can be **literals** (directly written values), variable names, function calls, operations, or subexpressions.

### 2.3. Statements Perform Actions

A **statement** specifies an action in the program flow. For example:

```python
so_ban = 3          # Assignment statement.
so_ban += 1         # Augmented assignment statement.
print(so_ban)       # Expression statement: calls print.

if so_ban > 0:      # Conditional statement.
    print("Còn sách")
```

In Python, standard assignment using `=` is a **statement**, not an operator yielding a value that can be arbitrarily nested inside expressions. Python also has the **assignment expression** `:=` with its own syntax and scope, covered later.

Do not infer from Python syntax that every language separates assignment and expressions the same way: some languages allow assignments to serve as the value of an expression.

### 2.4. Pure Computations and Side Effects

Two expressions with the same return value can **behave differently** if one mutates state:

```python
def binh_phuong(x: int) -> int:
    return x * x


lich_su: list[int] = []

def tinh_va_ghi_log(x: int) -> int:
    lich_su.append(x)
    return x * x


assert binh_phuong(4) == 16
assert tinh_va_ghi_log(4) == 16
assert lich_su == [4]
```

`tinh_va_ghi_log` also modifies `lich_su` in addition to its return value. Side effects make **evaluation order** and **call count** important when reading expressions.

## 3. Operators and Operands

An **operator** is a symbol or keyword denoting a processing operation; an **operand** is a value or expression that an operator acts on.

In `a + b`, the operator `+` has two operands `a` and `b`. In `-a`, the `-` sign is a **unary** operator. In `a if cond else b`, the condition controls choosing one of two result branches.

### 3.1. Grouping by Purpose

| Group | Typical Python syntax | Purpose |
| --- | --- | --- |
| Arithmetic | `+`, `-`, `*`, `/`, `//`, `%`, `**` | Numeric calculations. |
| Comparison | `==`, `!=`, `<`, `<=`, `>`, `>=` | Create conditions based on value relations. |
| Logical | `not`, `and`, `or` | Combine/negate conditions, with short-circuiting. |
| Bitwise | `&`, `|`, `^`, `~`, `<<`, `>>` | Manipulate bits of integers or supported types. |
| Membership | `in`, `not in` | Check if a value is in a set/sequence/mapping. |
| Object identity | `is`, `is not` | Check whether two names/references point to the same object. |
| Assignment | `=`, `+=`, `-=`, etc. | Update a name binding or data location. |
| Conditional expression | `a if cond else b` | Choose a value based on a condition. |

**One symbol can have different meanings depending on operand types.** For example, `+` adds numbers, but can also concatenate two strings or join two lists. An operator having the same symbol does not mean the same result type or the same cost.

```python
assert 2 + 3 == 5
assert "CS" + "101" == "CS101"
assert [1, 2] + [3] == [1, 2, 3]
```

For strings or lists, `+` typically creates a new result structure; its cost depends on length, not \(O(1)\) by default as in fixed-width machine integer addition.

## 4. Arithmetic Operators and Easily Confused Cases

### 4.1. Six Basic Operations

```python
a, b = 17, 5

assert a + b == 22
assert a - b == 12
assert a * b == 85
assert a / b == 3.4
assert a // b == 3
assert a % b == 2
assert 2 ** 5 == 32
```

| Operator | Example | Meaning for Python integers |
| --- | --- | --- |
| `+` | `17 + 5` | Sum. |
| `-` | `17 - 5` | Difference. |
| `*` | `17 * 5` | Product. |
| `/` | `17 / 5` | True division; returns `float` in ordinary integer arithmetic. |
| `//` | `17 // 5` | Integer division using **floor**. |
| `%` | `17 % 5` | Remainder compatible with floor division. |
| `**` | `2 ** 5` | Exponentiation. |

Dividing by 0 with ordinary division operators raises `ZeroDivisionError`; this condition must be handled in specifications of programs that receive external input.

### 4.2. Floor Division Does Not Mean Truncating Toward 0

In Python, for integers and \(b\neq0\):

\[
a = (a//b)\cdot b + (a\bmod b).
\]

The `//` operator rounds the quotient toward **negative infinity**, not always dropping the fractional part toward 0.

```python
assert  7 // 3 == 2
assert -7 // 3 == -3     # floor(-2.333...) = -3
assert -7 % 3 == 2
assert  7 % -3 == -2
assert -7 == (-7 // 3) * 3 + (-7 % 3)
```

In many languages, negative integer division and the sign of the remainder follow different rules. When porting algorithms between languages, **never assume `//` or `%` always have the same semantics**.

### 4.3. Exponentiation and Unary Minus

Python has a notable rule:

```python
assert -3 ** 2 == -9       # Equivalent to -(3 ** 2)
assert (-3) ** 2 == 9
assert 2 ** -2 == 0.25     # Negative exponent: 2 ** (-2)
assert 2 ** 3 ** 2 == 512  # 2 ** (3 ** 2)
```

The `**` operator **associates right-to-left** in chains of exponentiations. A unary minus on the **left** applies after exponentiation, whereas an exponent expression on the **right** may contain a unary operator. Therefore, when combining negative signs and exponentiation, **use parentheses to make intent explicit**.

### 4.4. Operations and Result Types

```python
assert 7 / 2 == 3.5
assert isinstance(7 / 2, float)
assert 7 // 2 == 3
assert isinstance(7 // 2, int)
assert 7 + 2.0 == 9.0
```

Mixing operand types affects the result type. Do not treat every arithmetic expression as operations over exact, unbounded mathematical integers: floating-point numbers have representation error, integers in some languages have fixed bit widths, and some domain types require custom rules.

## 5. Comparison Operators: Value, Identity, and Relations

### 5.1. Comparing Values

```python
so_luong = 5

assert (so_luong == 5) is True
assert (so_luong != 0) is True
assert (so_luong >= 3) is True
assert (so_luong < 5) is False
```

**`==` checks equality; `=` is assignment.** This is a crucial syntactic distinction in Python:

```python
so_luong = 5        # Bind name to value 5.
la_nam = so_luong == 5  # Produce bool value.
assert la_nam is True
```

Trying `if so_luong = 5:` is a Python syntax error. In some other languages, assignment inside a condition is valid yet prone to logic bugs; follow the rules of the language in use.

### 5.2. `==` vs. `is`

`==` typically checks **value equality** as defined by the data type; `is` checks **object identity**.

```python
a = [1, 2]
b = [1, 2]
c = a

assert a == b       # Equal contents.
assert a is not b   # Two distinct list objects.
assert c is a       # Same object.

x = None
assert x is None    # Recommended way to check for None.
```

Do not use `is` to check whether two numbers or strings have **equal values**, because internal optimizations may cause immutable objects to be shared in certain cases. Use `==` for value comparison and `is None` to check the singleton object `None`.

### 5.3. Chained Comparisons

Python allows:

```python
x = 5
assert 0 <= x < 10
assert (0 <= x) and (x < 10)
```

The expression `0 <= x < 10` is a **chained comparison**; it is logically equivalent to two comparisons joined with `and`, and the middle operand is **evaluated once** in the chained comparison.

This matters if the middle operand is a function call with side effects. Do not replace a chained comparison with an expression calling a function twice without considering side effects.

### 5.4. Membership

```python
ma_sach = "BK-127"
danh_sach_ma = ["BK-127", "BK-128"]
so_luong_theo_ma = {"BK-127": 3}

assert ma_sach in danh_sach_ma
assert "BK-129" not in danh_sach_ma
assert ma_sach in so_luong_theo_ma  # Checks dict keys.
```

`x in dict` checks the dictionary's **keys**, not values. If you need to check whether a value appears, you must use a different approach, such as `x in dict.values()`, which may have a different cost.

The complexity of `in` depends on the data structure: searching a `list` can be \(O(n)\), while in a `set` or `dict` it is typically expected \(O(1)\) under standard hash table assumptions.

## 6. Logical Operators and Short-Circuiting

### 6.1. Negation, Conjunction, and Disjunction

For logical values \(P,Q\):

| \(P\) | \(Q\) | `not P` | `P and Q` | `P or Q` |
| --- | --- | --- | --- | --- |
| False | False | True | False | False |
| False | True | True | False | True |
| True | False | False | False | True |
| True | True | False | True | True |

In business conditions:

```python
da_dang_nhap = True
con_sach = True
bi_khoa = False

co_the_muon = da_dang_nhap and con_sach and not bi_khoa
assert co_the_muon is True
```

### 6.2. Short-Circuit Evaluation

Python uses **short-circuit evaluation** for `and` and `or`:

- For `A and B`, if `A` is logically false, `B` **is not evaluated**.
- For `A or B`, if `A` is logically true, `B` **is not evaluated**.

```python
def co_phan_tu_dau(a: list[int]) -> bool:
    return len(a) > 0 and a[0] > 0


assert co_phan_tu_dau([]) is False
assert co_phan_tu_dau([7]) is True
```

If `a` is empty, the operand `a[0]` is never accessed, so no `IndexError` occurs. Reversing the two sides is no longer safe:

```python
# Unsafe for empty lists:
# return a[0] > 0 and len(a) > 0
```

Two expressions can be equivalent over valid Boolean values yet **not equivalent in runtime behavior** when one side can fail or has side effects.

### 6.3. `and` and `or` Do Not Necessarily Return `bool`

In Python, `and` and `or` return **one of their operands**, not always converting the result to `True` or `False`:

```python
assert ("" or "Mặc định") == "Mặc định"
assert ([1, 2] and [3]) == [3]
assert (0 and 99) == 0
assert (5 or 99) == 5
```

This is handy for fallback values, but also error-prone:

```python
so_luong = 0
gia_tri = so_luong or 10
assert gia_tri == 10  # Fails to preserve the valid quantity 0.
```

If `0` is a valid value and only `None` means no quantity was provided, check **explicitly**:

```python
def lay_so_luong(value: int | None) -> int:
    return 10 if value is None else value


assert lay_so_luong(0) == 0
assert lay_so_luong(None) == 10
```

### 6.4. Truthiness

In a conditional context, certain values are considered **falsy**, such as `False`, `None`, numeric 0, empty strings, and empty containers. Other values are typically **truthy**, according to the type's rules.

```python
assert bool([]) is False
assert bool("") is False
assert bool(0) is False
assert bool([0]) is True
```

The condition `if items:` often expresses "the container has elements" better than `if len(items) > 0:` in Python. However, do not rely on truthiness when business logic needs to distinguish **0, empty, None, and False**.

## 7. Operator Precedence: How Expressions Are Grouped

When an expression has multiple operators, **precedence** determines which operations are **syntactically bound** to which operands. For example:

```python
assert 2 + 3 * 4 == 14
assert (2 + 3) * 4 == 20
```

`*` has higher precedence than `+`, so `2 + 3 * 4` is grouped as `2 + (3 * 4)`. Parentheses change grouping when you want to express a different intent.

### 7.1. Introductory Python Precedence Table

The table runs from **highest to lowest precedence**. It summarizes common groups; Python's grammar documentation covers other specific cases.

| Relative level | Operators/constructs | Example |
| --- | --- | --- |
| High | Calls, attribute access, indexing, slicing | `f(x)`, `a[i]`, `obj.name` |
| | `**` | `2 ** 3` |
| | `+x`, `-x`, `~x` | `-n` |
| | `*`, `@`, `/`, `//`, `%` | `a * b` |
| | `+`, `-` | `a + b` |
| | `<<`, `>>` | `n << 2` |
| | `&` | `a & mask` |
| | `^` | `a ^ b` |
| | `\|` | `a \| b` |
| | Comparisons, `in`, `not in`, `is`, `is not` | `0 <= x < 10` |
| | `not` | `not ready` |
| | `and` | `ready and valid` |
| | `or` | `ready or fallback` |
| | `a if cond else b` | `x if ok else y` |
| Low | `lambda`, `:=` under specific syntactic rules | `lambda x: x + 1`, `(n := len(a))` |

**Note two easily confused exceptions:** in a chain of exponentiations, `**` associates right-to-left; and a unary minus on the left of a base behaves differently from a negative sign inside the **right-hand exponent**, as shown in `-3 ** 2` and `2 ** -2` in Section 4.

### 7.2. Associativity When Multiple Operators Share the Same Level

**Associativity** specifies how a chain of operators with the same precedence is grouped:

```python
assert 20 - 5 - 3 == 12       # (20 - 5) - 3
assert 20 / 5 / 2 == 2.0    # (20 / 5) / 2
assert 2 ** 3 ** 2 == 512   # 2 ** (3 ** 2)
```

Binary subtraction and division typically associate **left-to-right**, while exponentiation `**` associates **right-to-left**. Do not transform `a - (b - c)` into `a - b - c` if you want to preserve the result.

### 7.3. Combining Logic with Comparisons

```python
n = 6
co_quyen = True

assert (n > 0 and n < 10) is True
assert (n > 0 and n < 10 or co_quyen) is True
```

Because `and` has higher precedence than `or`, the expression:

```python
da_xac_thuc or la_quan_tri and con_quyen
```

is grouped as:

```python
da_xac_thuc or (la_quan_tri and con_quyen)
```

If the intent is "**authenticated or an administrator, and must still have permission**", write:

```python
(da_xac_thuc or la_quan_tri) and con_quyen
```

The two expressions differ in security: with `da_xac_thuc=True`, `con_quyen=False`, the first expression can still return True, while the second returns False.

### 7.4. Parentheses Are a Tool to Express Intent

Even if you know the precedence table, use parentheses in long or easily misread conditions:

```python
can_kiem_tra = (
    (so_luong > 0)
    and (da_xac_thuc or la_quan_tri)
    and (not bi_khoa)
)
```

Parentheses do not make every piece of code "automatically correct." They help readers verify **the intended structure**; they must be paired with specifications, tests, and side-effect control.

## 8. Precedence Differs from Evaluation Order

This is one of the most important distinctions in the lesson:

- **Precedence and associativity** specify how an expression is **syntactically grouped**.
- **Evaluation order** specifies **when** subexpressions are **executed**, including function calls and side effects.
- **Assignment and object mutation** determine which state is updated **after evaluation**.

For example, `f() + g() * h()` is grouped as `f() + (g() * h())` because `*` has higher precedence than `+`. That **does not mean** the machine must run `g()` before `f()`.

### 8.1. Python Generally Evaluates Operands Left-to-Right

```python
thu_tu: list[str] = []


def lay_so(ten: str, gia_tri: int) -> int:
    thu_tu.append(ten)
    return gia_tri


ket_qua = (
    lay_so("A", 2)
    + lay_so("B", 3) * lay_so("C", 4)
)

assert ket_qua == 14
assert thu_tu == ["A", "B", "C"]
```

In this Python example, call A is evaluated before B and C according to operand-order rules, even though the multiplication between B and C is grouped **inside** the addition.

Pure operations can make execution order hard to observe. But when functions write logs, update lists, or access external resources, this order becomes part of program behavior.

**Do not generalize Python's rules to every language.** Other languages specify operand order and side effects differently; read the corresponding specification before relying on order.

### 8.2. Logical Operators Can Skip a Subexpression

```python
lan_goi: list[str] = []


def kiem_tra(ten: str, ket_qua: bool) -> bool:
    lan_goi.append(ten)
    return ket_qua


ket_qua = kiem_tra("A", False) and kiem_tra("B", True)
assert ket_qua is False
assert lan_goi == ["A"]

lan_goi.clear()
ket_qua = kiem_tra("A", True) or kiem_tra("B", False)
assert ket_qua is True
assert lan_goi == ["A"]
```

Thus `and` and `or` have both precedence rules and **conditional evaluation** rules. Not evaluating an operand also means its side effects do not occur.

### 8.3. Chained Comparisons Do Not Evaluate the Middle Operand Twice

```python
dem = 0


def doc_so() -> int:
    global dem
    dem += 1
    return 5


assert 0 < doc_so() < 10
assert dem == 1
```

If rewritten as `0 < doc_so() and doc_so() < 10`, when the first half is True, `doc_so()` will run **twice**. For a function fetching data from the network or reading mutable state, two calls can return two different results.

### 8.4. Conditional Expressions Evaluate Exactly One Result Branch

```python
thu_tu: list[str] = []


def chon(ten: str) -> str:
    thu_tu.append(ten)
    return ten


ket_qua = chon("nhanh") if True else chon("cham")
assert ket_qua == "nhanh"
assert thu_tu == ["nhanh"]
```

The condition is evaluated first; only the result expression of the selected branch is evaluated. An `if/else` statement may be clearer if each branch contains multiple operations or side effects.

### 8.5. Practical Rules

For expressions with side effects:

1. Make the order of function calls explicit.
2. Check whether operators short-circuit.
3. Avoid algebraic transformations if they **change the number of function calls**.
4. If intent is hard to read, split into **multiple intermediate assignment statements**.

For example, replace:

```python
ket_qua = lay_gia() * lay_so_luong() - tinh_giam_gia()
```

with:

```python
don_gia = lay_gia()
so_luong = lay_so_luong()
giam_gia = tinh_giam_gia()
ket_qua = don_gia * so_luong - giam_gia
```

This is illustrative code assuming the functions are already defined. Splitting helps express the **desired order**, simplifies logging, and lets you inspect intermediate values. It can change behavior if the earlier functions relied on side effects occurring in a different order, so refactoring must preserve requirements.

## 9. Assignment: Updating the Binding Between Name and Value

In Python:

```python
so_ban = 3
so_ban = so_ban + 2
assert so_ban == 5
```

In the second assignment, the program:

1. **Evaluates the right-hand side** `so_ban + 2` using the current value of `so_ban`, obtaining 5.
2. **Rebinds the name** `so_ban` so that it references the result.

This is not a mathematical equation \(x=x+2\) to be satisfied simultaneously. In mathematics, that equation has no solution over integers; in a program, it describes a **state transition over time**.

### 9.1. A Simple State Model

We can describe variables using an **environment** mapping names to values:

\[
\sigma=\{\texttt{so\_ban}\mapsto3\}.
\]

After `so_ban = so_ban + 2`, the new state is:

\[
\sigma'=\{\texttt{so\_ban}\mapsto5\}.
\]

Assignment performs the state change:

\[
\boxed{\sigma \xrightarrow{\texttt{so\_ban=so\_ban+2}}\sigma'.}
\]

This model is helpful when reasoning about programs. For real Python, we must add a layer of references to **objects** to explain cases where two variables point to a mutable list.

### 9.2. Assignment Does Not Necessarily Copy the Object

```python
danh_sach_a = [1, 2]
danh_sach_b = danh_sach_a

danh_sach_b.append(3)

assert danh_sach_a == [1, 2, 3]
assert danh_sach_b is danh_sach_a
```

Both names `danh_sach_a` and `danh_sach_b` reference **the same list object**. `append` **mutates the object**, so reading through either name sees the change.

```text
Before:
  danh_sach_a ─┐
               ├──> list [1, 2]
  danh_sach_b ─┘

After danh_sach_b.append(3):
  danh_sach_a ─┐
               ├──> list [1, 2, 3]
  danh_sach_b ─┘
```

### 9.3. Rebinding a Name vs. Mutating an Object

```python
a = [1, 2]
b = a

b = b + [3]

assert a == [1, 2]
assert b == [1, 2, 3]
assert b is not a
```

For `list`, `b + [3]` creates a **new list**, and then the name `b` is rebound. `a` still references the old list.

Conversely:

```python
a = [1, 2]
b = a

b += [3]

assert a == [1, 2, 3]
assert b is a
```

For ordinary `list` objects, `+=` performs an **in-place** extension, so both names see the change. This difference is explained in the augmented assignment section.

### 9.4. Shallow Copies and Nested Elements

To obtain a new list **not shared at the outermost layer**, you can use:

```python
a = [1, 2]
b = a.copy()
b.append(3)

assert a == [1, 2]
assert b == [1, 2, 3]
assert b is not a
```

However, a list's `copy()` creates a **shallow copy**. Inner child objects may still be shared:

```python
a = [[1], [2]]
b = a.copy()

b[0].append(99)

assert a == [[1, 99], [2]]
assert b == [[1, 99], [2]]
assert b is not a
assert b[0] is a[0]
```

If child objects also need to be separated, consider deep copying with an appropriate policy. Yet **not every object should or can be deep-copied**; network connections, open files, or OS resources require their own lifecycle rules.

## 10. Augmented Assignment and In-Place Updates

The syntax:

```python
x += 1
x -= 2
x *= 3
x //= 2
x %= 5
```

is called **augmented assignment**.

### 10.1. With Immutable Integers

```python
x = 10
x += 5
assert x == 15

y = x
x += 1
assert x == 16
assert y == 15
```

With `int`, the update creates or obtains an integer result and rebinds the name `x`. The value referenced by `y` is not modified.

### 10.2. With Mutable Lists

```python
a = [1, 2]
b = a

a += [3, 4]

assert a == [1, 2, 3, 4]
assert b == [1, 2, 3, 4]
assert a is b
```

For `list`, `+=` uses in-place extension behavior. Conversely, `a = a + [3, 4]` typically creates a new list and rebinds the name.

**Do not treat `x += y` as completely equivalent in all respects to `x = x + y`.** Custom types can define `__iadd__` (*in-place addition*) differently from `__add__`; with complex assignment targets like attributes or container elements, the number of times the target expression is evaluated can also differ.

### 10.3. Mutating Operations vs. Operations That Create New Objects

| Syntax for Python `list` | Typical behavior | Impact on aliases |
| --- | --- | --- |
| `a.append(x)` | Mutates list object. | All names pointing to the list see the change. |
| `a.extend(xs)` | Mutates list object. | Aliases see the change. |
| `a += xs` | Extends list in place. | Aliases see the change. |
| `a = a + xs` | Creates a new list and rebinds name. | Old aliases do not change automatically. |
| `a = a.copy()` | Creates a shallow copy. | Outer list is not shared, though inner elements may still be shared. |

These rules are specific to **Python lists**. Do not generalize that `+=` on every data type always mutates in place, or that `+` on every type always creates a new object.

### 10.4. Augmented Assignment on an Element or Attribute

```python
diem = {"A": 7}
diem["A"] += 1
assert diem["A"] == 8
```

With target `diem["A"]`, there are two conceptual parts: fetch the old value, compute the augmented result, and assign the result back into that slot. For complex targets, language rules govern how many times the target location expression is evaluated; avoid writing code that depends on hard-to-read side effects in target expressions.

**A `+=` operation is not automatically atomic when multiple threads modify data concurrently.** Appropriate synchronization mechanisms are still required; you cannot conclude from short notation that lost updates are prevented.

## 11. Multiple Assignment, Chained Assignment, and Destructuring

### 11.1. Assigning Multiple Values (*Unpacking*)

```python
ma_sach, so_luong = "BK-127", 3
assert ma_sach == "BK-127"
assert so_luong == 3
```

The right-hand side produces or supplies a sequence of values, and the names on the left receive the corresponding parts. The number of elements must match the target structure unless a starred collection syntax is used.

```python
dau, *giua, cuoi = [10, 20, 30, 40]

assert dau == 10
assert giua == [20, 30]
assert cuoi == 40
```

If the number of elements does not match, Python typically raises `ValueError` during unpacking. This acts as a form of data-structure check right at the assignment site.

### 11.2. Swapping Two Variables Without an Explicit Temporary Variable

```python
a = 7
b = 9
a, b = b, a

assert a == 9
assert b == 7
```

Before assigning to the targets, Python evaluates the right-hand expressions `b, a` using their **old** values. The intermediate result is used to assign to `a` and `b` respectively.

Do not write:

```python
# WRONG if you want to swap:
# a = b
# b = a
```

because after the first statement, `a` already points to the old value of `b`; the second statement can no longer retrieve the old value of `a`.

### 11.3. Chained Assignment and the Risk of Object Sharing

```python
x = y = 0
x += 1
assert x == 1
assert y == 0
```

With immutable `int`, incrementing `x` does not alter the value referenced by `y`. However:

```python
a = b = []
a.append(7)
assert a == [7]
assert b == [7]
assert a is b
```

The list-creation expression `[]` is evaluated **only once**, and then **both names receive the same object**. If you need two independent lists:

```python
a = []
b = []
assert a == b
assert a is not b
```

A similar bug occurs with nested structures:

```python
rows = [[0] * 3] * 2
rows[0][0] = 9
assert rows == [[9, 0, 0], [9, 0, 0]]
```

How to create independent rows:

```python
rows = [[0] * 3 for _ in range(2)]
rows[0][0] = 9
assert rows == [[9, 0, 0], [0, 0, 0]]
```

The bug is not in ordinary arithmetic multiplication; it is **multiplying a list containing a reference to the same child object**.

### 11.4. Assignment Order Across Multiple Targets Matters

With assignments like `a, a[0] = ...` or targets that have side effects, left-to-right target assignment order can produce hard-to-read behavior. Avoid complex nested assignments in business code; split into multiple statements and intermediate variables when needed.

**Safe rule:** multi-target assignment syntax works well for assigning independent names or simple swaps, but should not be used to obscure multiple updates to one object from different angles.

## 12. Assignment Expressions `:=`: Compute Once and Use Immediately

Python also has **assignment expressions** (commonly called the *walrus operator*) written `:=`. It binds a name to a result while simultaneously using that result inside a larger expression.

```python
ma_sach = ["BK-127", "BK-128", "BK-129"]

if (n := len(ma_sach)) > 2:
    thong_bao = f"Có {n} mã sách"
else:
    thong_bao = "Danh sách ngắn"

assert n == 3
assert thong_bao == "Có 3 mã sách"
```

The benefit is avoiding computing a result **twice** in reasonable cases. However, `:=` has its own syntactic rules and does not directly replace every `=`.

### 12.1. Example: Reading Line by Line from a Source

```python
from io import StringIO

nguon = StringIO("A\nB\n")
ket_qua: list[str] = []

while (line := nguon.readline()) != "":
    ket_qua.append(line.rstrip("\n"))

assert ket_qua == ["A", "B"]
```

The condition evaluates `nguon.readline()` **once per iteration**, assigns the result to `line`, and checks for termination via the empty string. With real text files, use resource-management mechanisms such as `with open(...)` and an appropriate error-handling policy.

### 12.2. Avoid Overuse

Compare:

```python
# Short but can be hard to read if nested deeply:
# result = process(x) if (x := transform(raw)) and check(x) else fallback()
```

If an assignment expression makes state flow hard to follow, split it into statements:

```python
x = transform(raw)
if x and check(x):
    result = process(x)
else:
    result = fallback()
```

This example is pseudocode in Python syntax, assuming the functions and `raw` already exist. Key takeaway: **being easy to prove and test** matters more than using fewer lines of code.

## 13. Bitwise Operators: Do Not Confuse Them with Logical Operators

The operators `&`, `|`, `^`, `~`, `<<`, `>>` act on the **bit representation** of integers (or follow semantics defined by a specific type).

### 13.1. Permission Mask Example

```python
READ = 1 << 0    # 001
WRITE = 1 << 1   # 010
DELETE = 1 << 2  # 100

permissions = READ | WRITE

assert permissions == 0b011
assert (permissions & READ) != 0
assert (permissions & DELETE) == 0

permissions |= DELETE
assert permissions == 0b111

permissions &= ~WRITE
assert permissions == 0b101
```

For Python `int`, the operator `~x` is equivalent to `-x-1` under Python's arbitrary-width signed integer model. Do not apply a "single-byte" bitwise complement rule without masking the width:

```python
assert ~5 == -6
assert (~5 & 0xFF) == 250
```

### 13.2. `&` Is Not Equivalent to `and` in Evaluation

```python
def fail_if_called() -> bool:
    raise RuntimeError("Function was called")


assert (False and fail_if_called()) is False
```

If `and` is replaced by `&` when both operands are `bool`, the right-hand side is still evaluated and the example will raise an exception.

`&` on Booleans may return a logical value consistent with bitwise conjunction, but **does not short-circuit**. On other types such as numeric arrays, bitwise operators may be defined for **element-wise** operations, completely unlike `and` in Python.

### 13.3. Precedence Between Bitwise and Comparison Operators

The `&` operator has **higher precedence than comparison** in Python. To avoid misreading and stay consistent with types that have custom rules, write:

```python
if (permissions & READ) == READ:
    duoc_doc = True
else:
    duoc_doc = False

assert duoc_doc is True
```

Bitmasks work well when a permission set consists of **independent flags**, though they do not replace checking conditions by user, object, and time. For instance, read permission on a document might also depend on sharing status or ownership.

## 14. Mathematical Results and Machine Results Can Differ

Program analysis must consider **data types and how computers represent numbers**, not just apply algebra over exact infinite real numbers.

### 14.1. Floating-Point Numbers and Representation Error

```python
assert 0.1 + 0.2 != 0.3
print(0.1 + 0.2)   # Typically displays 0.30000000000000004.
```

Most common Python `float` implementations are based on binary floating-point, which cannot represent every decimal fraction exactly. During addition, the result is rounded to fit representable values.

Therefore, do not compare two floating-point calculation results with `==` in all measurement problems. You can use **approximate equality** with suitable relative/absolute tolerances:

```python
import math

assert math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9, abs_tol=0.0)
assert math.isclose(1e-12, 0.0, rel_tol=0.0, abs_tol=1e-9)
```

**Do not choose tolerances arbitrarily.** An appropriate threshold depends on units, data range, instrument precision, and the consequences of deviation. For financial accounting, many systems require controlled decimal representation or the smallest integer currency unit.

### 14.2. Floating-Point Addition Is Not Strictly Associative

Over mathematical real numbers:

\[
(a+b)+c=a+(b+c).
\]

But in floating-point arithmetic with rounding, the two groupings can yield different results:

```python
a = 1e16
b = -1e16
c = 1.0

assert (a + b) + c == 1.0
assert a + (b + c) == 0.0
```

In `b + c`, adding 1 is too small relative to the magnitude of `b` to be preserved accurately in the representation used. When `a` is added afterward, the result can equal 0.

This demonstrates that **reordering parentheses to "optimize"** can alter machine results, even when equivalent in real-number algebra.

### 14.3. Division, Infinity, and NaN

Some floating-point systems have special values `inf` and `nan`:

```python
import math

nan = float("nan")
inf = float("inf")

assert nan != nan
assert math.isnan(nan)
assert math.isinf(inf)
assert not math.isfinite(inf)
```

**NaN is not equal to itself**, so the condition `x == x` should not be used to validate input data. Use `math.isnan`, `math.isfinite`, or an appropriate validation mechanism.

In Python, `1.0 / 0.0` still raises `ZeroDivisionError`; do not infer from the existence of `float("inf")` that dividing by 0 automatically returns infinity.

### 14.4. Integers and Overflow

Python `int` can grow its number of digits according to available memory, so it does not overflow by a "32-bit" rule in ordinary integer addition:

```python
lon = 2 ** 100
assert lon + 1 > lon
```

However, integer types in many other languages, array-computing libraries, or database fields have **fixed widths** and explicit limits. When porting algorithms, inspect:

- The valid integer range.
- Behavior when exceeding limits: error, wraparound, truncation, or other language/type behavior.
- Type conversion and division rules.

An algorithm that is correct for mathematical integers can still fail in implementation if **the data type lacks sufficient range**.

### 14.5. Using `Decimal` for the Money Example

```python
from decimal import Decimal

don_gia = Decimal("120000")
so_luong = 3
giam = Decimal("0.10")

tam_tinh = don_gia * so_luong
tong = tam_tinh * (Decimal("1") - giam)

assert tong == Decimal("324000.00")
```

The string `"0.10"` is converted into an exact decimal according to the declared digits, rather than passing through the inexact binary representation of `float`. For real money calculations, you still need **rounding policies, currency units, and discount application timing**—simply switching data types is not enough.

## 15. Conditional Expressions and Business Logic

Expressions do more than compute numbers. They also enforce **decision rules**. Mistakes in grouping conditions can alter access control, inventory, or fee calculation.

### 15.1. Book-Borrowing Conditions

A library specifies that a user may borrow a book when:

1. The account is **active**.
2. Borrowing is not blocked.
3. The current borrow count has not reached the limit.
4. At least one eligible copy is available.

Written explicitly:

```python
def co_du_quyen_muon(
    tai_khoan_hoat_dong: bool,
    bi_khoa: bool,
    dang_muon: int,
    han_muc: int,
    so_ban_kha_dung: int,
) -> bool:
    if dang_muon < 0 or han_muc < 0 or so_ban_kha_dung < 0:
        raise ValueError("Counters cannot be negative")

    return (
        tai_khoan_hoat_dong
        and (not bi_khoa)
        and (dang_muon < han_muc)
        and (so_ban_kha_dung > 0)
    )


assert co_du_quyen_muon(True, False, 2, 5, 1) is True
assert co_du_quyen_muon(True, True, 2, 5, 1) is False
assert co_du_quyen_muon(True, False, 5, 5, 1) is False
assert co_du_quyen_muon(True, False, 2, 5, 0) is False
```

Putting **each condition on its own line** helps readers compare against the natural-language requirement. However, this rule only checks the values **received**; in a real application, they must also come from an **authoritative source** and control concurrent state changes.

### 15.2. One Misplaced Parenthesis Can Create a Logic Vulnerability

Suppose an access rule allows access when:

> "(Is staff **or** is administrator) **and** account is not disabled."

Correct:

```python
def duoc_truy_cap(la_nhan_vien: bool,
                  la_quan_tri: bool,
                  bi_vo_hieu: bool) -> bool:
    return (la_nhan_vien or la_quan_tri) and not bi_vo_hieu
```

Incorrect:

```python
def duoc_truy_cap_sai(la_nhan_vien: bool,
                      la_quan_tri: bool,
                      bi_vo_hieu: bool) -> bool:
    return la_nhan_vien or la_quan_tri and not bi_vo_hieu
```

Counterexample:

```python
assert duoc_truy_cap(True, False, True) is False
assert duoc_truy_cap_sai(True, False, True) is True
```

Because `and` has higher precedence than `or`, the incorrect version lets a **disabled staff member** pass the check whenever `la_nhan_vien=True`.

**Permission checks must be placed at a trusted execution layer**, not only in the user interface. A correct expression is useless if the program accepts an "is administrator" flag from untrusted input without verification.

### 15.3. De Morgan's Laws When Negating Conditions

For two Boolean conditions:

\[
\neg(P\land Q)\equiv(\neg P)\lor(\neg Q),
\]

\[
\neg(P\lor Q)\equiv(\neg P)\land(\neg Q).
\]

Example:

```python
duoc_muon = co_the_muon and con_sach
phai_tu_choi = not duoc_muon

assert phai_tu_choi == ((not co_the_muon) or (not con_sach))
```

In a **pure Boolean** context, the formulas hold. However, for expressions with side effects or non-Boolean types, transforming and reordering operands can change runtime behavior; short-circuiting must still be considered.

### 15.4. Writing Early Guard Conditions

A practical approach is to check exclusionary conditions first:

```python
def tinh_phi_muon(so_ngay: int, muc_phi_moi_ngay: int | None) -> int:
    if so_ngay < 0:
        raise ValueError("so_ngay must be non-negative")
    if muc_phi_moi_ngay is None:
        raise ValueError("Fee schedule not set")
    if muc_phi_moi_ngay < 0:
        raise ValueError("Fee cannot be negative")

    return so_ngay * muc_phi_moi_ngay


assert tinh_phi_muon(4, 2000) == 8000
assert tinh_phi_muon(0, 2000) == 0
```

This separates **data validation** from **calculation**, avoiding long expressions filled with error-handling branches. Note that `None` means "no fee schedule yet," whereas 0 can be a **valid free-tier fee**.

## 16. Assignment and Loop Invariants

Iteration and recursion are typically understood through **step-by-step state changes**. Assignment is the key operation for describing state transitions inside a loop.

### 16.1. Example: Summing with an Accumulator Variable

```python
def tong_cac_so(a: list[int]) -> int:
    tong = 0
    i = 0

    while i < len(a):
        tong += a[i]
        i += 1

    return tong


assert tong_cac_so([]) == 0
assert tong_cac_so([4, -1, 7]) == 10
```

Before each iteration, we have the invariant:

\[
\boxed{\texttt{tong}=\sum_{j=0}^{i-1}a_j,\qquad
0\le i\le |a|.}
\]

**Initialization:** with `i=0`, no elements have been added yet; the empty sum is 0, so the invariant holds.

**Maintenance:** each iteration adds `a[i]` to `tong` and increments `i` by 1. Hence after the iteration, `tong` equals the sum of the first `i` elements under the new value of `i`.

**Termination:** the loop stops when `i==len(a)` (since it starts at 0 and increases by one). The invariant tells us `tong` equals the sum of the entire list.

**Guaranteed termination:** `len(a)-i` decreases by 1 each iteration and cannot decrease forever while `i < len(a)`, assuming no other agent changes the list size during execution.

### 16.2. Assignment Order in a Loop Can Change the Algorithm

Correct:

```python
tong = 0
i = 0
while i < len(a):
    tong += a[i]
    i += 1
```

If changed to:

```python
# WRONG when the intent is to sum from a[0]:
# i += 1
# tong += a[i]
```

we may skip the first element and access out of bounds at the end. Assignment changes state **the moment it executes**, so statement order is tied to the invariant.

### 16.3. When Multiple-Variable Assignment Preserves Old State

Consider the Fibonacci sequence:

```python
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n cannot be negative")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


assert [fibonacci(i) for i in range(7)] == [0, 1, 1, 2, 3, 5, 8]
```

At the start of iteration \(k\):

\[
a=F(k),\qquad b=F(k+1).
\]

The assignment `a, b = b, a + b` **evaluates both right-hand expressions using old values**; the result is \(a'=F(k+1)\), \(b'=F(k+2)\).

If written as:

```python
# NOT EQUIVALENT:
# a = b
# b = a + b
```

then when computing `b`, `a` has already changed. The new state will no longer match the Fibonacci recurrence.

This shows how **structured simultaneous assignment** keeps code close to state-transition equations without needing separate temporary variables.

## 17. Assignment in Concurrent Programs and Storage Systems

An assignment statement inside a function does not by itself guarantee a correct result when multiple threads, processes, or services update data concurrently.

### 17.1. "Read – Compute – Write" Is a Sequence of Steps

Suppose a shared variable represents remaining book copies, initially 1. Two threads both want to borrow a copy:

```text
Thread A: read available = 1
Thread B: read available = 1
Thread A: check available > 0 => True
Thread B: check available > 0 => True
Thread A: write available = 0 and create loan A
Thread B: write available = 0 and create loan B
```

The result can be **two successful loans for one copy of a book**, even though the final inventory count is still 0.

The expression `available > 0` was true at **read time**, but does not guarantee the condition still holds at write time. `available -= 1` in application code does not turn the entire sequence "check + decrement + create loan" into an atomic transaction.

### 17.2. Conditional Updates in a Database

One solution is to perform a conditional quantity update in a database capable of coordinating transactions:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = 'BK-127'
  AND available_copies > 0;
```

The application must check **how many rows were actually updated**, and create the loan record inside a transaction with an appropriate isolation level. A single SQL statement does not solve every distributed-system issue or models with physical copy records; correctness also depends on **data invariants and business workflow**.

### 17.3. State Changes Need a Source of Truth

If multiple services each hold an `available_copies` variable in memory, each copy can become stale. Assigning `available_copies = 1` in service A does not automatically synchronize into service B.

This is the boundary between **assignment within a program** and **system state updates**:

| Scope | What to consider |
| --- | --- |
| Local variable in a sequential function | Statement order, data types, invariants. |
| Object shared across functions | Aliasing, side effects, data ownership. |
| Object updated by multiple threads | Synchronization, atomic operations, memory ordering. |
| Database | Transactions, isolation levels, constraints, and locks. |
| Multiple services over a network | Latency, retries, consistency, and idempotency. |

Do not infer a transaction policy solely from a concise expression in code.

## 18. Computational Cost Also Depends on Expressions and Data Types

An operation is commonly assigned \(O(1)\) cost in an algorithmic model **only under the assumption that operand sizes and the corresponding operation have constant cost**.

### 18.1. Adding Numbers vs. Concatenating Sequences

```python
assert 3 + 4 == 7
assert "CS" + "101" == "CS101"
```

In a fixed-width machine integer model, addition can be treated as \(O(1)\). However, string concatenation usually must create a result containing all characters, with cost depending on length.

When joining many segments:

```python
parts = ["Cấu trúc", "dữ liệu", "và", "thuật toán"]
text = " ".join(parts)
assert text == "Cấu trúc dữ liệu và thuật toán"
```

`" ".join(parts)` clearly expresses combining the segments in one pass. For large strings, building the result from a list of parts is generally preferable to repeated concatenation creating unnecessary intermediates; exact cost also depends on the runtime and optimization strategy.

### 18.2. Indexing vs. Key Lookup

```python
items = [10, 20, 30]
counts = {"BK-127": 3}

assert items[2] == 30
assert counts["BK-127"] == 3
```

Both expressions look like `[...]`, yet **dynamic array indexing** and **hash table key lookup** have different structures and complexity assumptions. For custom containers, element access can even invoke business logic, network queries, or expensive computations.

Therefore, when analyzing algorithms, you must know **the object type and how the operator is implemented**, not just look at the symbol.

### 18.3. Expressions Can Trigger I/O Operations

```python
# Illustrates the idea, assuming api is already created:
# total = api.get_price(book_id) * count
```

An operand `api.get_price(book_id)` can call an external service and wait on the network. Evaluation order, timeouts, and repeated calls to that function directly impact performance and reliability.

A good practice is to **separate I/O from pure computation** when possible:

```python
# Value is read once; then computed purely:
# price = api.get_price(book_id)
# total = price * count
```

An I/O call can fail or return stale results; an assignment storing the result does not guarantee the data remains valid afterward.

## 19. Common Pitfalls

| Mistake | Why it is wrong or dangerous | How to handle |
| --- | --- | --- |
| Confusing `=` with `==`. | Assignment differs from equality testing; syntax also varies by language. | Keep update statements and comparison expressions distinct. |
| Assuming a higher-precedence operator **must execute before** the left operand. | Precedence is **grouping**, not full evaluation order. | Check language rules and side effects. |
| Omitting parentheses in long `and`/`or` conditions. | Conditions may be grouped differently from intent. | Write conditions across lines and group explicitly. |
| Using `x is y` to check numeric/string value equality. | `is` checks object identity. | Use `==` for values, `is None` for `None`. |
| Using `x or default` when 0 is a valid value. | 0 is falsy and will be replaced by the default. | Check `x is None` or a specific missing state. |
| Forgetting short-circuiting and calling a function twice. | Side-effect order and call counts change. | Store intermediate results or keep order explicit. |
| Writing `a = b = []` thinking two lists are independent. | Both names reference the same list. | Create each list separately. |
| Confusing `a += xs` with `a = a + xs` on lists. | One mutates in place, one creates a new list. | Check data type and aliases. |
| Using `[[0]*m]*n` for a matrix needing independent rows. | Every row may point to the same inner list. | Use a comprehension to create each row. |
| Thinking `//` on negative numbers always truncates toward 0. | Python uses floor for integer division. | Check the definition of division and remainder. |
| Thinking `-3 ** 2` is \((-3)^2\). | Python groups unary minus and exponentiation differently from that intuition. | Use `(-3) ** 2` if you want to square a negative number. |
| Using `==` to require exact float matches. | Representation and rounding errors occur. | Choose precision/types or compare within tolerance. |
| Assuming augmented assignment is atomic across threads. | It may involve read, compute, write, and side effects. | Use synchronization/transactions appropriate to scope. |
| Reordering float additions assuming strict associativity. | Rounding can change the result. | Preserve requirement semantics and test accuracy. |
| Forgetting to reject invalid input data. | Division by zero, out-of-bounds index, wrong types. | State preconditions and validate at data boundaries. |
| Assuming `+` or `[]` always costs \(O(1)\). | Cost depends on operand types and sizes. | Analyze according to actual data structures. |

## 20. Testing Expressions and Assignments Against Specification

Instead of running a program and seeing if it "looks right," design tests around three questions:

1. **Values:** does the expression yield the right result on representative inputs?
2. **State:** which variables and objects change after execution?
3. **Order/side effects:** how many times are functions called, which conditions are skipped, and do unexpected errors occur?

### 20.1. Building a Prediction Table

Given:

```python
x = 6
y = 4
```

Compute before running:

| Expression | Grouping | Value |
| --- | --- | --- |
| `x + y * 2` | `x + (y * 2)` | 14 |
| `(x + y) * 2` | `(x + y) * 2` | 20 |
| `x // y` | Floor division | 1 |
| `x % y` | Remainder | 2 |
| `x > 3 and y < 2` | `(x > 3) and (y < 2)` | False |
| `not x == y` | `not (x == y)` | True |
| `x ** 2 + y` | `(x ** 2) + y` | 40 |
| `x if x > y else y` | Chooses x because condition is true | 6 |

### 20.2. Boundary-Value Testing

For a function handling quantities, test:

- `0`: valid or treated as "not provided"?
- Negative numbers: rejected if disallowed by the domain?
- `None`: handled separately from `0`?
- Large values: could they overflow types in the environment?
- Non-finite floats: could they enter the calculation?
- Wrong types: does the program report errors in a controlled manner?

For containers, test empty lists, single elements, and nested data. For permission logic, test all small Boolean combinations to find counterexamples to condition grouping.

### 20.3. Testing Object Independence

```python
def tao_hai_gio_hang_doc_lap() -> tuple[list[str], list[str]]:
    return [], []


a, b = tao_hai_gio_hang_doc_lap()
a.append("BK-127")

assert a == ["BK-127"]
assert b == []
assert a is not b
```

Checking only the **value** of `a` is insufficient to catch unintended sharing. You must also verify `b` did not change.

### 20.4. Testing Side Effects in Order

```python
log: list[str] = []


def danh_dau(ten: str, ket_qua: bool) -> bool:
    log.append(ten)
    return ket_qua


ket_qua = (
    danh_dau("quyen", False)
    and danh_dau("ton_kho", True)
)

assert ket_qua is False
assert log == ["quyen"]
```

This test confirms `ton_kho` is not called when `quyen` is already False. However, do not rely on short-circuiting as the sole security mechanism: permission data must be verified from a trusted source.

### 20.5. Verification with Invariants and Counterexamples

A test can prove **one case is wrong** if input is valid and output violates the specification. Yet passing thousands of tests does not by itself prove correctness for **all** inputs.

For loops, write invariants; for floating-point expressions, state the domain and precision; for data updates, specify preconditions/postconditions and system invariants. Such reasoning complements testing rather than replacing implementation tests.

## 21. Practice Exercises and Solutions

### Exercise 1 — Precedence of Addition and Multiplication

Given the expression:

```python
result = 8 + 4 * 3 - 2
```

Compute its value and rewrite it with parentheses to clarify grouping.

**Answer:** multiplication is evaluated inside its group first:

\[
8+(4\cdot3)-2=18.
\]

Written `(8 + (4 * 3)) - 2`, the result is 18. If written `(8+4)*(3-2)`, the result becomes 12—a different expression.

### Exercise 2 — Negative Signs and Exponentiation

Predict the results:

```python
a = -4 ** 2
b = (-4) ** 2
c = 2 ** 3 ** 2
d = 2 ** -3
```

**Answer:**

- `a = -16` because `-(4 ** 2)`.
- `b = 16` because the base is `-4`.
- `c = 512` because `2 ** (3 ** 2) = 2 ** 9`.
- `d = 0.125` because the exponent is `-3`.

Parentheses should be used whenever the intended base/exponent is not obvious.

### Exercise 3 — Negative Integer Division

Given:

```python
a = -11 // 4
b = -11 % 4
c = 11 % -4
```

Compute the values and verify the quotient–remainder identity.

**Answer:**

`a=-3`, `b=1`, because \(-11=(-3)\cdot4+1\). For `c`, we have `11 // -4 == -3` and `11 % -4 == -1`, because \(11=(-3)\cdot(-4)+(-1)\).

If you compute quotients by truncating toward 0, you will mispredict Python's `//` semantics.

### Exercise 4 — Conditions with `and` and `or`

Rule:

> "The user **is authenticated**, and (**has read permission** or **is an administrator**)."

Write the correct expression, then find a counterexample for the incorrect expression:

```python
da_xac_thuc and con_quyen_doc or la_quan_tri
```

**Correct answer:**

```python
da_xac_thuc and (con_quyen_doc or la_quan_tri)
```

**Counterexample:** `da_xac_thuc=False`, `con_quyen_doc=False`, `la_quan_tri=True`. The incorrect expression returns True because `or la_quan_tri` sits outside the authentication requirement; the correct expression returns False.

### Exercise 5 — Short-Circuiting and Division by Zero

Program:

```python
x = 0
result = (x != 0) and (10 / x > 2)
```

Does this raise a zero-division error?

**Answer:** no. The left side `x != 0` is False so Python does not evaluate `10 / x > 2`; `result=False`. If the order is swapped or a non-short-circuiting operator is used, the program can fail.

### Exercise 6 — Logical Operators Returning Operands

Predict:

```python
x = 0 or 5
y = [] or [1, 2]
z = "hello" and ""
```

**Answer:** `x=5`, `y=[1,2]`, `z=""`. `or` takes the first truthy operand or the last operand; `and` takes the first falsy operand or the last operand. This is Python-specific behavior, not converting all values to `bool`.

### Exercise 7 — Shared Objects

Given:

```python
a = [10, 20]
b = a
b.append(30)
b = b + [40]
```

What are the final values of `a` and `b`?

**Answer:** after `append`, the shared object becomes `[10,20,30]`. Next, `b + [40]` creates a new list and the name `b` is rebound:

```python
assert a == [10, 20, 30]
assert b == [10, 20, 30, 40]
assert a is not b
```

### Exercise 8 — Augmented Assignment vs. Ordinary Assignment

Consider two snippets:

```python
# Snippet A
a = [1]
b = a
a += [2]

# Snippet B
x = [1]
y = x
x = x + [2]
```

**Answer:** in snippet A, `a is b` remains True and both become `[1,2]`. In snippet B, `x is y` becomes False: `x=[1,2]`, `y=[1]`.

Explain based on **in-place mutation** of lists for `+=` and creating a new list for `+`.

### Exercise 9 — Swapping and Fibonacci Updates

Given:

```python
a, b = 2, 3
a, b = b, a + b
```

What are the values after the second statement?

**Answer:** `a=3` and `b=5`, because both right-hand expressions read the old state `a=2`, `b=3`. If written as two sequential assignments, the result can differ.

### Exercise 10 — Matrix with Shared Rows

Given:

```python
m = [[0] * 2] * 3
m[1][0] = 7
```

Predict `m` and fix the initialization.

**Answer:** `m == [[7,0],[7,0],[7,0]]` because all three rows reference the same inner list. Use:

```python
m = [[0] * 2 for _ in range(3)]
m[1][0] = 7
assert m == [[0, 0], [7, 0], [0, 0]]
```

### Exercise 11 — Floating-Point Error

Why can the following fail?

```python
assert 0.1 + 0.2 == 0.3
```

**Answer:** these decimal fractions cannot be represented exactly in binary float, so the sum is rounded and may differ from the representation of `0.3`. For measurements, use an appropriate tolerance; for exact money, consider decimal numbers or the smallest integer unit.

### Exercise 12 — Counting Function Calls

Given:

```python
log = []


def f(name, result):
    log.append(name)
    return result


value = f("A", True) or f("B", True) and f("C", False)
```

What is `value` and what is in `log`?

**Answer:** the expression is grouped as `f("A",True) or (f("B",True) and f("C",False))`. Because A returns True, `or` short-circuits, so B and C **are not called**; `value=True` and `log == ["A"]`.

### Exercise 13 — Conditional Expressions and the Value 0

An API returns the number of copies remaining in stock, or `None` if inventory has not been counted yet. Code:

```python
def gia_tri_mac_dinh(x: int | None) -> int:
    return x or 10
```

Where is the bug and how should it be fixed?

**Answer:** if `x=0` has been counted, the function returns 10, corrupting the data. Use `return 10 if x is None else x`. The value 0 and an unknown value are two different concepts.

### Exercise 14 — Proving a Prefix-Sum Invariant

Given the algorithm:

```python
p = [0]
for x in a:
    p.append(p[-1] + x)
```

State the invariant.

**Solution outline:** after processing \(k\) elements:

\[
|p|=k+1,\qquad
p_k=\sum_{i=0}^{k-1}a_i.
\]

Initialization \(k=0\) has `p=[0]`. Each step appends the previous sum plus the next element. From this, the sum of any half-open slice \([l,r)\) can be computed as \(p_r-p_l\), if \(0\le l\le r\le n\).

### Exercise 15 — Inventory Update Under Concurrency

A program processes borrow requests as follows:

```python
# Pseudocode:
# if available > 0:
#     available -= 1
#     create_loan()
```

Why can this snippet fail when two requests run concurrently, even though every condition and operator is correct?

**Solution outline:** reading `available`, checking, decrementing the variable, and creating the loan are multiple steps that can interleave. Two requests can both observe one available copy before updating, then both create loans. Appropriate **concurrency coordination / transactions** are needed to protect the invariant "never lend more copies than exist."

### Exercise 16 — Distinguishing Precedence and Evaluation Order

Suppose functions `A()`, `B()`, `C()` take no arguments, each logs its name and returns a number. In Python, for:

```python
result = A() + B() * C()
```

answer two separate questions:

1. How is the operator structure grouped?
2. In what order are the function calls evaluated?

**Answer:** grouped as `A() + (B() * C())`; the calls are evaluated in the order **A, B, C** in Python. Operator precedence only explains grouping; it does not automatically mandate "B must run before A."

## 22. Checklist When Reading or Writing Expressions

Before confirming that code using expressions/assignments is correct, check:

| Question | Passing criterion |
| --- | --- |
| What are the inputs and valid domain? | Know types, boundary values, potentially missing data. |
| What quantity does the expression compute? | Clear meaning, units, and result type. |
| Could assignment be confused with comparison? | Distinguish `=`, `==`, and `is`. |
| Are operators grouped as intended? | Use parentheses wherever easily misread. |
| Does evaluation order matter? | Note side effects and function call counts. |
| Is there short-circuiting? | Do not accidentally skip required actions or access before checking. |
| What type do `and`/`or` return? | Do not assume Boolean output if operands are non-bool. |
| Does assignment create a new object? | Know when only a reference name changes vs. mutating a shared object. |
| Are there aliases or shallow copies? | Check nested objects and unintended sharing. |
| Is numeric arithmetic accurate enough for requirements? | Consider floats, overflow, division, and rounding. |
| Do conditions use authoritative data? | Never trust unverified input for permissions/quotas. |
| Can updates occur concurrently? | Use synchronization, invariants, or transactions when needed. |
| Is the operator cost appropriate? | Analyze by data type, not just symbol. |
| Are there small counterexamples? | Test empty data, 0, negatives, None, duplicates, large numbers, boundaries. |
| Have results been verified? | Have tests for values, state, and invariants after necessary steps. |

## 23. Summary

**Expressions** produce values; **operators** combine or transform those values; **assignments** bind results to names or data locations, changing program state. To read a line of code accurately, you must understand all three aspects:

- **How expressions are grouped:** depends on precedence, associativity, and parentheses. For example, `2 + 3 * 4` differs from `(2+3)*4`.
- **How expressions are evaluated:** in Python, ordinary operands are evaluated under language rules, while `and`, `or`, and conditional expressions can skip a branch. Precedence **does not mean** function-call order.
- **How state changes:** `x = x + 1` is a state transition, not an algebraic equation; two variables can reference the same mutable object; `+=` is not always equivalent to `x = x + y`.

When using arithmetic, examine the runtime semantics of **floor division, remainder, exponentiation, negative signs, floats, and type widths**. When writing business conditions, separate permission rules, check for missing values, and protect data invariants. When updating state shared by multiple components, concise assignment syntax does not replace **synchronization and transactions**.

A bug-reducing habit is to ask before every expression: **"Which values are being read? In what order are they combined? Are any operations skipped? And after this line, which exact names or objects have changed?"** Answering these clearly builds the foundation for studying functions, control structures, algorithms, data structures, and program correctness at higher levels of complexity.
