# Static Type Checking, Dynamic Type Checking, and Error Detection Timing

> **Chapter:** Programming Languages  
> **Focus:** Understanding when data types are checked and what evidence deems a program valid; distinguishing pre-execution checking from runtime checking; and recognizing the limits of both when data passes through APIs, databases, networks, and external components.

Imagine a library system receiving a book loan request:

```json
{
  "book_id": "BK-127",
  "quantity": "3"
}
```

The `quantity` field is a **string** `"3"`, whereas the program needs an **integer** to check copy counts. This mismatch can be caught:

- **Before the program runs**, if source code passes a string where an integer is required and a type checker can analyze that path.
- **When executing an operation**, if the actual runtime type does not support the operation, such as directly adding a string and an integer in Python.
- **At the data ingress boundary**, when the system explicitly validates JSON against a contract and rejects a non-integer `quantity`.
- **Much later**, if the program silently coerces or ignores the mismatch and produces corrupted business results.

No single type-checking mechanism solves every situation on its own. What matters is understanding **what each mechanism knows, when it knows it, and under which assumptions**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain data types, valid operations, type errors, and data contracts.
2. Distinguish **static type checking** from **dynamic type checking**.
3. Separate the **static/dynamic** axis from **compiled/interpreted**, **strong/weak typing**, and **explicit/inferred typing**.
4. Identify at which stages syntax errors, type errors, runtime errors, data errors, and logic errors can be detected.
5. Read examples of static typing in Java/TypeScript, dynamic typing in Python, and optional type checking in Python.
6. Explain runtime checks that still exist in many statically typed languages.
7. Apply **union types**, **type narrowing**, **generics**, **type inference**, and **gradual typing** at a foundational level.
8. Understand why static types do not prove full program correctness, and why dynamic types do not mean every error is discovered late.
9. Design input validation at **trust boundaries** for JSON, HTTP, SQL, and network messages.
10. Choose an appropriate combination of type checking, testing, and data constraints for real problems.

## 2. What Does a Data Type Express?

A **data type** (*type*) supplies a set of rules about values and the operations applicable to them. In richer type models, it can also express structure, capabilities, behavior, ownership, or finer-grained constraints.

Examples:

| Type | Illustrative values | Common valid operations |
| --- | --- | --- |
| Integer | `3`, `-1` | Addition, subtraction, comparison, counting. |
| String | `"BK-127"` | Concatenation, substring search, length. |
| Boolean | `True`, `False` | Conditional branching, logical negation. |
| List of integers | `[1, 2, 3]` | Iteration, indexing, summing when types and values fit. |
| Book object | `Book(id, title)` | Reading attributes or calling defined methods. |

In Python:

```python
so_ban = 3
ma_sach = "BK-127"

assert so_ban + 2 == 5
assert ma_sach + "-A" == "BK-127-A"
```

However:

```python
# In Python, this expression raises TypeError when executed:
# 3 + "2"
```

The `+` operator works for both numeric addition and string concatenation, yet that **does not mean** any pair of types can be added together.

### 2.1. Type vs. Business-Valid Value

Suppose a program declares `quantity` as an integer. Values `-3`, `0`, and `2` are all valid integers, yet library lending policy may specify:

\[
1\le\text{quantity}\le5.
\]

A standard type system can confirm "this is an integer", yet **cannot necessarily confirm** "it lies between 1 and 5". Domain range rules require separate validation unless an expressive refinement/constraint system and verifier are used.

### 2.2. Types Are Part of Contracts Between Components

When a function takes `quantity: int` and returns `total: int`, it documents expectations between **caller** and **callee**.

When an API receives JSON over the network, the contract may also require:

- Field `quantity` must be present.
- Value must be an integer, not a string or float.
- Value must fall within a specific range.
- `book_id` must have a valid format and reference an existing book.
- The caller must be authorized to perform the action.

**Type checking** protects part of the contract; **data validation and business rules** protect the rest.

## 3. Static Type Checking vs. Dynamic Type Checking

### 3.1. Static Type Checking

**Static type checking** inspects program structure **before executing the checked paths**, using declared types, inferred types, and type-system rules.

TypeScript example:

```typescript
function double(quantity: number): number {
  return quantity * 2;
}

const ok = double(3);

// TypeScript type checker reports an error:
// const wrong = double("3");
```

Analyzing the call `double("3")`, the checker sees the parameter expects `number` while the argument is `string`. It can report this **before the call ever runs**.

This is particularly valuable when the bug sits in an untested branch or when a developer changes the signature of a widely called function.

### 3.2. Dynamic Type Checking

**Dynamic type checking** uses information about values/objects **during execution**. At an operation or call, the runtime checks actual types and either allows or rejects the operation.

Python example:

```python
def double(quantity):
    return quantity * 2


assert double(3) == 6
assert double("3") == "33"
```

In Python, `"3" * 2` **raises no type error**: it is string repetition and evaluates to `"33"`. If the business expected a copy count of 6, this is a **logic/semantic bug**, even though the program executes validly under Python's type rules.

If we instead try:

```python
def add_one(quantity):
    return quantity + 1


assert add_one(3) == 4

# Calling add_one("3") raises TypeError in Python
# on addition between str and int.
```

The key difference: under dynamic checking, an operation is checked against **actual value types when it runs**. If execution never reaches the faulty operation, that bug may go unobserved during that run.

### 3.3. Foundational Comparison Table

| Aspect | Static type checking | Dynamic type checking |
| --- | --- | --- |
| Typical timing | Before executing checked code: compile time, analysis, or separate tool run. | When code runs and executes type-sensitive operations. |
| Basis | Declared/inferred types, syntactic structure, and type relations. | Actual runtime objects/values and their behavior. |
| Key advantages | Can uncover errors on unexecuted paths; aids refactoring and IDE tooling. | Flexibly handles values determined at runtime; runtime governs real operations. |
| Limitations | Bounded by available info and type expressiveness; does not prove all business rules. | Errors may surface only when specific paths and values occur. |
| Are tests still needed? | **Yes.** | **Yes.** |
| Is external input validation still needed? | **Yes.** | **Yes.** |

"Static typing" and "dynamic typing" describe **checking mechanisms**, not an overall ranking of which language is better.

## 4. Do Not Confuse Static/Dynamic with Compiled/Interpreted

A common misconception:

> "Compiled languages are statically typed; interpreted languages are dynamically typed."

This statement is **false**.

**Compilation** translates a program into another representation, such as machine code or bytecode. **Interpretation** is a way of executing a program representation. Modern runtimes combine multiple stages: ahead-of-time compilation, bytecode, interpreters, JITs, and runtime optimization.

**Type checking** is a separate question: determining which operations or value combinations are permitted under a set of rules.

### 4.1. Contrasting Examples

| Technology/Language | Typical type checking | Typical execution pipeline |
| --- | --- | --- |
| **Java** | Primarily static, with runtime checks for specific operations. | Compiles to bytecode; JVM may interpret and/or JIT-compile. |
| **TypeScript** | Static type checking on TypeScript code. | Usually transpiled to JavaScript, then executed on a JS runtime. |
| **Python** | Primarily dynamic; optional static checkers for type hints. | Usually compiled to bytecode and executed by the Python runtime. |
| **C#** | Static type checking alongside some dynamic mechanisms. | Compiles through intermediate representations and runs on a suitable runtime. |
| **JavaScript** | Primarily dynamic. | Runtimes use interpreters, JITs, and runtime optimizations. |

Python having a bytecode compilation stage **does not turn Python into a mandatory statically typed language**. Java running on a JVM with a JIT **does not eliminate Java's static type system**.

### 4.2. Diagram of Possible Stages

```mermaid
flowchart TD
    S["Source code"] --> P["Lexical and syntactic analysis"]
    P --> T{"Static type-checking step?"}
    T -->|Yes| C["Check type relations per language rules"]
    T -->|No or optional| E["Emit/prepare execution representation"]
    C -->|Valid| E
    C -->|Error| R["Diagnostics before running affected code"]
    E --> X["Execution"]
    X --> D{"Runtime value/type checks"}
    D -->|Allowed| O["Produce result or continue"]
    D -->|Violated| F["Runtime error"]
```

This diagram is a general model. Not every compiler has these exact steps or order; some systems have **optional** static checking while runtime operations are checked continuously.

## 5. What Kinds of Errors Exist and When Do They Surface?

Before asking "will static or dynamic typing catch this?", ask **what kind of error it is**.

| Error category | Example | When it can be detected |
| --- | --- | --- |
| **Syntax** | Missing closing delimiter or invalid statement structure. | When the parser processes source code, typically before running it. |
| **Static type** | Passing a string to a parameter typed strictly as number. | When the checker analyzes code; depends on language/mode. |
| **Runtime type** | Calling a missing method on an actual value; invalid cast. | When the corresponding operation executes. |
| **Value/precondition** | Division by zero, index out of range, negative quantity. | At runtime, or earlier if analysis/proof tools can verify the condition. |
| **Business logic** | Issuing two loans when one copy remains; wrong fee calculation. | Through tests, specifications, verification, or production symptoms. |
| **Resource/environment** | File missing, network timeout, DB unreachable. | Usually upon resource access; possibly earlier via environment checks. |
| **Concurrency** | Two concurrent requests overwrite and lose an update. | Under suitable interleavings; detectable via specialized analysis/testing. |

### 5.1. Syntax Errors Are Not Type Errors

```python
# Not valid Python code:
# if quantity > 0
#     print(quantity)
```

The parser cannot process a conditional missing `:`. That is a **syntax error**.

Whereas:

```python
def f(x):
    return x + 1
```

is syntactically valid. It returns a number when `x=2` and raises `TypeError` when `x="2"`. The issue lies in **operations on actual types**, not missing punctuation.

### 5.2. Type Correctness Does Not Mean Logic Correctness

```python
def tinh_thanh_tien(so_luong: int, don_gia: int) -> int:
    return so_luong + don_gia  # Wrong formula, though both are int.
```

The function conforms completely to `int -> int` annotations, yet addition is the wrong formula if the intent is **quantity × unit price**.

A basic type system cannot deduce from a function name that multiplication was intended; it verifies **type constraints**, not arbitrary business requirements.

### 5.3. Early Error Detection Is a Goal, Not an Absolute Guarantee

If a static type system has enough information to prove code violates a type rule, it can report the error before execution. Yet a program that **passes the checker** can still:

- Fail when external data breaks the contract.
- Use the wrong mathematical formula.
- Index an out-of-bounds position.
- Hit `null/None` at an unchecked point.
- Suffer concurrency races or I/O failures.

Do not read "type check passed" as "the program is proven completely bug-free".

## 6. Static Type Checking Illustrated in TypeScript

### 6.1. A Simple Type Contract

```typescript
function loanCount(quantity: number): number {
  return quantity * 2;
}

const valid = loanCount(3);

// Type error if checker is active:
// const invalid = loanCount("3");
```

In `loanCount("3")`, the checker sees a `string` argument incompatible with `number`, **without needing to call the function**.

However, the annotation does not guarantee `quantity` is a **non-negative integer**: TypeScript's `number` includes floating-point values and JavaScript's special numeric values (`NaN`, `Infinity`). Enforcing "non-negative integer copy count" requires additional checks.

### 6.2. Checking Structural Field Access

```typescript
type Book = {
  id: string;
  title: string;
  available: number;
};

function label(book: Book): string {
  return book.title + " (" + book.available + ")";
}

const book: Book = {
  id: "BK-127",
  title: "Data Structures",
  available: 3,
};

const text = label(book);

// Type error: field "available" requires number.
// const wrong: Book = { id: "BK-128", title: "A", available: "3" };
```

The checker detects missing fields or mismatched field types wherever the type system knows the expected structure.

### 6.3. TypeScript Usually Erases Type Checks from Emitted JavaScript

A TypeScript example:

```typescript
function increment(x: number): number {
  return x + 1;
}
```

After compiling to plain JavaScript, type annotations are erased into an equivalent form:

```javascript
function increment(x) {
  return x + 1;
}
```

Therefore, if an external caller sends `"3"` to the JavaScript function at runtime, `"3" + 1` yields `"31"` under JS rules instead of 4. **TypeScript type declarations alone do not turn the JavaScript runtime into an automatic external-data validator.**

Note: project tooling and build settings determine whether code emission is blocked on type errors; never assume every TypeScript error prevents deployment/execution unless your build pipeline enforces it.

### 6.4. Unexecuted Bugs Can Still Be Flagged

```typescript
function rarelyCalled(x: number): number {
  return x * 10;
}

if (false) {
  // Checker can still flag the invalid argument type:
  // rarelyCalled("never");
}
```

Static type checking analyzes **source code** rather than only branches triggered during one run. Exact diagnostics depend on checker settings and reachability rules, yet you do not have to wait for the broken branch to execute.

## 7. Dynamic Type Checking Illustrated in Python

### 7.1. Validity Determined on Actual Objects

```python
def cong(a, b):
    return a + b


assert cong(2, 3) == 5
assert cong("BK-", "127") == "BK-127"

try:
    cong(2, "3")
except TypeError:
    pass
else:
    raise AssertionError("Expected a type error")
```

`cong` works with any types supporting `+`. When passed `int` and `str`, the runtime rejects the operation.

This illustrates **operation-based polymorphism** often associated with *duck typing*: what matters is whether objects support the needed behavior, not inheriting from one named class.

### 7.2. Duck Typing Is Flexible Yet Needs Contracts

```python
def tong_do_dai(cac_gia_tri):
    tong = 0
    for x in cac_gia_tri:
        tong += len(x)
    return tong


assert tong_do_dai(["A", "BC"]) == 3
assert tong_do_dai([(1, 2), [3]]) == 3
```

The function does not require elements to be `str`; it requires them to support `len` returning a summable length.

Yet if an element is integer `10`, `len(10)` raises `TypeError` at runtime. Flexibility does not mean an operation makes sense for every kind of data.

### 7.3. Only One Branch Contains the Bug

```python
def chuyen_doi(x, su_dung: bool):
    if su_dung:
        return x + 1
    return 0


assert chuyen_doi("wrong-type", False) == 0

# Calling chuyen_doi("wrong-type", True) raises TypeError.
```

With `su_dung=False`, execution skips the failing addition. One successful run **does not prove** the other branch is valid.

### 7.4. Explicit Runtime Checks

```python
def tang_so_ban(quantity: object) -> int:
    if type(quantity) is not int:
        raise TypeError("quantity must be a Python integer")
    if quantity < 0:
        raise ValueError("quantity must not be negative")
    return quantity + 1


assert tang_so_ban(3) == 4
```

Using `type(quantity) is int` here is deliberate: in Python, `bool` subclasses `int`, so `isinstance(True, int)` returns `True`. For a copy-count contract, we usually **do not want** `True` interpreted as 1 book copy.

Checking `type(...) is int` is a strict choice for built-in `int`; if business rules accept other integer types, design the check accordingly rather than applying it blindly.

### 7.5. Dynamic Checks Can Run Proactively at Boundaries

You do not have to wait for `TypeError` deep inside an algorithm. A dynamically typed program can check:

1. Types and structure immediately on data ingress.
2. Business-valid value ranges.
3. Permissions and existence of referenced records.
4. Invariants before mutating state.

Thus data errors can be caught **very early at runtime**, before causing side effects in the system.

## 8. Python Type Hints Do Not Automatically Check Parameters at Runtime

Python supports **type hints** so humans, IDEs, and tools like mypy or Pyright can analyze programs.

```python
def add_one(quantity: int) -> int:
    return quantity + 1


assert add_one(3) == 4
```

`quantity: int` and `-> int` document the intended contract. Yet standard Python runtime **does not reject calls** merely because arguments mismatch annotations:

```python
def echo(quantity: int) -> int:
    return quantity  # No automatic type checking happens here.


assert echo("3") == "3"
```

Calling `echo("3")` performs no integer-only operation and returns the string. Even though the annotation says `-> int`, the runtime neither converts nor rejects the string.

### 8.1. Two Distinct Verification Layers

A Python project can combine:

| Layer | Tool or mechanism | What it does |
| --- | --- | --- |
| Pre-execution analysis | mypy, Pyright, or similar checker. | Detects type inconsistencies across analyzed code. |
| Execution | Python runtime. | Runs operations on actual objects; can raise `TypeError`. |
| Boundary validation | Manual checks or schema libraries. | Checks whether external data obeys the contract. |
| Testing | Unit/property/integration tests. | Verifies business outputs, side effects, and edge cases. |

These layers complement one another. Writing annotations **without running a checker** does not mean static type checking is actually happening in your workflow.

### 8.2. Example a Checker Can Catch

```python
def tinh_tong(quantity: int, unit_price: int) -> int:
    return quantity * unit_price


# Static checkers normally flag this call:
# total = tinh_tong("3", 120_000)
```

However, if data comes from `json.loads`, has overly broad types, or involves `Any`, the checker lacks evidence about concrete runtime values. Validation on ingress remains essential.

### 8.3. Type Annotations Are Not Runtime Constraints

```python
from dataclasses import dataclass


@dataclass
class Book:
    title: str
    copies: int


book = Book(title="Algorithms", copies="3")
assert book.copies == "3"
```

By default, `dataclass` does not enforce annotation types at runtime. You can add `__post_init__` or use a validation library with explicit contracts; in that case, **the added checking code**—not the annotations themselves—protects runtime data.

### 8.4. Python Illustrates Gradual Typing

A program can begin with dynamic code and progressively add annotations to critical parts. Checkers analyze annotated regions while permitting unannotated parts under configured policies.

This allows incremental adoption of static checks, though assurance depends on **annotation coverage**, **strictness mode**, and places relying on untyped `Any`.

## 9. Type Inference Does Not Mean Dynamic Typing

**Type inference** means tooling deduces types from expressions and context instead of requiring the programmer to annotate every binding manually.

In TypeScript:

```typescript
const quantity = 3;       // Checker infers appropriate numeric type.
const bookId = "BK-127";  // String/literal type information.

// Checker errors because adding number and string does not yield
// a number under explicit type contract:
// const nextQuantity: number = quantity + bookId;
```

In Java:

```java
var quantity = 3; // Local variable inferred as int.
// quantity = "three"; // Compile error: cannot assign String to int.
```

The `var` keyword in Java **does not make the variable dynamically typed**. The compiler infers its type at declaration and applies static type rules to all subsequent uses.

### 9.1. Explicit vs. Inferred Is an Orthogonal Axis

| Question | Possibilities |
| --- | --- |
| When are types checked? | Before running (static), while running (dynamic), or hybrid. |
| How are types written? | Explicit, inferred, or mixed. |
| How is code executed? | AOT compiled, interpreted, bytecode, JIT, or hybrid. |

A language can have **strong type inference while remaining statically checked**. Missing `int` beside every variable **is not sufficient** to conclude a program is dynamically typed.

### 9.2. Inference Does Not Guess Business Intent

```typescript
const quantity = 3;
const unitPrice = 120000;
const total = quantity + unitPrice; // Valid number type.
```

The checker infers `total` is `number`. Yet if the intent is line-item total, the formula must be `quantity * unitPrice`. Type inference enforces operator compatibility, not business formulas.

## 10. Nominal Typing, Structural Typing, and Compatibility

Different type systems define "do two values have compatible types?" using different criteria.

### 10.1. Nominal Typing

A nominal type model uses **declared names and explicit inheritance/interface implementation** to determine compatibility.

Java example:

```java
class BookId {
    final String value;
    BookId(String value) { this.value = value; }
}

class UserId {
    final String value;
    UserId(String value) { this.value = value; }
}

// BookId id = new UserId("U-01"); // Incompatible types.
```

Even though both `BookId` and `UserId` wrap a string, they are separate classes and cannot be assigned to one another automatically.

This prevents accidentally passing a **user ID** where a **book ID** is expected.

### 10.2. Structural Typing

A structural type system looks at **which members a value has**, rather than only its declared type name.

TypeScript example:

```typescript
type HasId = { id: string };

type Book = {
  id: string;
  title: string;
};

function printId(value: HasId): string {
  return value.id;
}

const book: Book = { id: "BK-127", title: "Algorithms" };
printId(book); // Structurally valid: Book has id: string.
```

Structural typing helps when diverse objects support a common operational shape. Yet if `BookId` and `UserId` are mere aliases for `string`, the checker will not tell them apart; a project may need **branded types**, wrappers, or nominal identifiers.

### 10.3. Structural Typing Does Not Prove Data Provenance

Two objects both having `id: string` may still represent distinct business entities. A book code and user code can share a string structure while differing in meaning.

Type systems can be structured to distinguish **identity semantics**, provided you encode it in types/contracts rather than expecting the checker to guess from variable names.

## 11. Union Types and Type Narrowing

A real value may belong to **one of several types**. Union types represent this directly:

```typescript
function formatId(id: string | number): string {
  if (typeof id === "number") {
    return id.toString();
  }
  return id.toUpperCase();
}
```

Inside the `typeof id === "number"` branch, the checker knows `id` is `number`; in the remaining branch, it knows `id` is `string` within the analyzed scope. Narrowing a broad type to a more specific type via control-flow checks is called **type narrowing**.

### 11.1. Why Can't You Call Every Method on a Union?

```typescript
function unsafe(id: string | number): string {
  // Invalid without narrowing:
  // return id.toUpperCase();
  return String(id);
}
```

`toUpperCase` is not defined on `number`. The checker rejects calling it on the union unless there is proof the value is a string, reducing runtime errors.

### 11.2. Result Types Expressing Success and Failure

Instead of returning either a Book object or throwing implicitly, a function can express outcomes as two branches:

```typescript
type Result<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

type Book = { id: string; title: string };

function describe(result: Result<Book>): string {
  if (result.ok) {
    return result.value.title;
  }
  return "Error: " + result.error;
}
```

The `ok` field is a **discriminant**, letting the checker determine which variant holds. This explicitly models expected cases like "book not found" instead of using a result type silent about failure.

### 11.3. Narrowing Relies on Runtime Checks Yet Has Limits

Runtime checks such as `typeof` or `instanceof` supply evidence to the checker. However, if an object is unexpectedly mutated via another alias or an unsafe cast bypasses rules, static reasoning may no longer hold at runtime.

In code with heavy side effects or shared mutable data, minimize the gap between **check** and **use**, control ownership, and maintain invariants.

## 12. `null`, `None`, and "Potentially Missing Value" Bugs

A type that may either hold a value or be absent is a frequent source of bugs:

```python
def tim_ten_sach(ma: str) -> str | None:
    if ma == "BK-127":
        return "Introduction to Algorithms"
    return None


ten = tim_ten_sach("BK-999")

# Calling ten.upper() when ten is None raises AttributeError in Python.
```

### 12.1. Python Uses Explicit Checks

```python
ten = tim_ten_sach("BK-999")

if ten is None:
    thong_bao = "Not found"
else:
    thong_bao = ten.upper()

assert thong_bao == "Not found"
```

With `str | None` and an appropriate checker, tooling warns if string methods are called before ruling out `None`.

### 12.2. TypeScript with `strictNullChecks`

When `strictNullChecks` is enabled, TypeScript distinguishes `string` from `string | null`:

```typescript
function findTitle(id: string): string | null {
  return id === "BK-127" ? "Algorithms" : null;
}

const title = findTitle("BK-999");

// Under strictNullChecks, this line is unsafe:
// title.toUpperCase();

const shown = title === null ? "Not found" : title.toUpperCase();
```

If strict null checks are disabled in configuration, the checker may permit risky calls. **Guarantees depend on configuration**, not just the `.ts` file extension.

### 12.3. "Absent" Differs from Valid Values

For book inventory, `0` means **known to have zero copies**. That differs from `None`/`null`, which can represent **unknown**, **uncounted**, or **not applicable** depending on the contract.

```python
def hien_thi_so_luong(n: int | None) -> str:
    if n is None:
        return "Not inventoried"
    return str(n)


assert hien_thi_so_luong(0) == "0"
assert hien_thi_so_luong(None) == "Not inventoried"
```

Avoid `n or 10` in Python to default quantities, because `0` is falsy and would silently become `10`.

### 12.4. Null-Safe Types Do Not Solve All Bad Data

A non-nullable type can still receive **malformed objects from external sources** if code uses unsafe casts or skips validation.

Null safety is helpful, yet does not replace checking **schema, value domains, record existence, and permissions**.

## 13. Generics and Parametric Polymorphism

**Generics** let an algorithm or container operate across multiple types while preserving **type relationships**.

TypeScript example:

```typescript
function first<T>(items: T[]): T | undefined {
  return items[0];
}

const firstNumber = first([2, 4, 6]);
const firstString = first(["A", "B"]);
```

`T` represents an unspecified type **used consistently** across the signature. Given an array of numbers, the checker infers `T` is number; given strings, `T` is string.

Returning `T | undefined` reflects that the array might be empty. That is a **safer signature choice** than promising `T` unconditionally without validating non-emptiness.

### 13.1. Generics in Python

```python
from typing import TypeVar

T = TypeVar("T")


def first_or_none(items: list[T]) -> T | None:
    return items[0] if items else None


assert first_or_none([2, 4]) == 2
assert first_or_none(["A", "B"]) == "A"
assert first_or_none([]) is None
```

This signature helps Python type checkers. Runtime does not block calls violating annotations if the body can still execute on the passed arguments.

### 13.2. Generics Differ from `Any`

With generic `T`, tools track "input contains T, so output is T or absent". With overly broad `Any`, operations pass without verifying relationships across positions.

Choose generics when **positions in a signature share a type constraint**; use flexible dynamic types only when truly needed and while accounting for reduced static assurance.

### 13.3. Generics Do Not Prove Value-Level Constraints

`first_or_none([1,2,3])` returns an integer by signature, yet the type system does not prove "the list has at least one element". Some languages/libraries offer `NonEmptyList` or other mechanisms to express that property.

Checking strength depends on **how invariants are encoded in types**, not merely whether generics are used.

## 14. `Any`, `unknown`, Type Assertions, and Checking Escape Hatches

### 14.1. `Any` in TypeScript

```typescript
let raw: any = "3";

// Static checking may allow this unsafe usage:
const value: number = raw;
```

`any` disables or bypasses substantial type checking. When used, the checker can no longer assure `value` is actually a number at runtime.

A `.ts` codebase that spreads `any` across layers can still suffer numerous runtime type errors.

### 14.2. `unknown` Requires Checking Before Use

```typescript
function parseQuantity(raw: unknown): number {
  if (typeof raw !== "number") {
    throw new TypeError("quantity must be a number");
  }
  if (!Number.isInteger(raw) || raw < 0) {
    throw new RangeError("quantity must be a non-negative integer");
  }
  return raw;
}

const quantity = parseQuantity(3);
```

An `unknown` value can be anything, yet the checker **forbids using it arbitrarily** as a number or string before checking. This is valuable at untrusted data boundaries.

### 14.3. Static Casts Do Not Validate at Runtime

```typescript
type Book = { id: string; title: string };

// Do not treat this as JSON validation:
// const book = externalValue as Book;
```

`as Book` in TypeScript primarily instructs the checker how to treat the type. It **does not emit runtime code** to verify the object actually has string fields `id` and `title`.

For untrusted external sources, run a **real validation function or validator library** and admit data into typed core logic only after checks succeed.

### 14.4. Static Checking Makes Assumptions About the Outside World

A checker may trust:

- Type declarations of a library.
- Signatures written by developers.
- Asserted types after a cast.
- Assumptions about already-checked objects.

If declarations are inaccurate or runtime returns data breaking the contract, the program can fail despite passing the checker. This is an **information gap between the type model and real values**, not evidence that static checking is pointless.

## 15. Statically Typed Languages Still Have Runtime Type Errors

Many statically typed languages **still need runtime checks** because an object's exact type may only be known at runtime, or because operations consume external data.

### 15.1. Java and Downcasting

```java
Object value = "BK-127";

if (value instanceof String) {
    String bookId = (String) value;
    System.out.println(bookId.length());
}
```

The static type of `value` is `Object`, while at runtime it refers to a `String`. The `instanceof` check supplies evidence for a safe cast.

If an invalid cast is attempted:

```java
Object value = Integer.valueOf(3);
// Compiles under cast rules, but throws
// ClassCastException at runtime:
// String bookId = (String) value;
```

The compiler knows a cast **might** be valid statically, yet cannot be certain of the concrete runtime class. The JVM checks it at runtime.

### 15.2. Java Can Still Throw Null and Array-Bounds Exceptions

```java
String title = null;
// title.length();  // NullPointerException at runtime.

int[] counts = {1, 2, 3};
// int x = counts[10]; // ArrayIndexOutOfBoundsException at runtime.
```

Java being statically typed does not guarantee operations cannot fail at runtime. Nulls, out-of-bounds indices, I/O, and value-dependent conditions still need checking or handling.

### 15.3. Some Runtime Checks Protect Language Invariants

For example, Java checks array element types at runtime on certain assignments. That rejects storing the wrong object class into an array even when declared types permitted the operation statically.

Thus, "static typing" does not mean "runtime never checks types". How checks are split is a design choice of the language and runtime.

### 15.4. Type-Safety Errors vs. Business Errors

`ClassCastException` is a runtime type error. Yet a transaction issuing two loans for a single available copy when every value has the right type is a **business-invariant error**, not a cast error.

To conclude a program is correct, you must inspect **types, values, state, and system conditions**.

## 16. Trust Boundaries: Type Declarations Do Not Validate JSON

Data arriving across **networks, files, external systems, or user input** originates outside the checker's control over actual runtime structure.

For example, a TypeScript server may define:

```typescript
type LoanRequest = {
  bookId: string;
  quantity: number;
};
```

Yet a client can still send:

```json
{
  "bookId": "BK-127",
  "quantity": "3"
}
```

You cannot conclude from `LoanRequest` that incoming JSON bytes **automatically conform to those types**. You must validate actual parsed values.

### 16.1. Validating Input in TypeScript Using `unknown`

```typescript
type LoanRequest = {
  bookId: string;
  quantity: number;
};

function parseLoanRequest(value: unknown): LoanRequest {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) {
    throw new TypeError("Request must be an object");
  }

  if (!("bookId" in value) || !("quantity" in value)) {
    throw new TypeError("Missing required field");
  }

  const bookId = value.bookId;
  const quantity = value.quantity;

  if (typeof bookId !== "string" || bookId.trim() === "") {
    throw new TypeError("bookId must be a non-empty string");
  }
  if (typeof quantity !== "number" ||
      !Number.isInteger(quantity) || quantity < 1 || quantity > 5) {
    throw new RangeError("quantity must be an integer from 1 to 5");
  }

  return { bookId, quantity };
}

const checked = parseLoanRequest({
  bookId: "BK-127",
  quantity: 3,
});
```

Notice the clear separation:

1. Input enters as `unknown`.
2. Runtime checks verify object shape and field presence.
3. Checks validate field types and **value ranges**.
4. Only then is `LoanRequest` constructed for downstream code.

Real applications also consider ID normalization, string length limits, disallowed fields, payload size limits, and security checks. This function illustrates validation principles, **not a complete validator for arbitrary JSON**.

### 16.2. Python: `json.loads` Knows Nothing About Business Contracts

```python
import json

raw = '{"book_id": "BK-127", "quantity": "3"}'
data = json.loads(raw)

assert data["quantity"] == "3"
assert type(data["quantity"]) is str
```

The JSON parser validates **valid JSON syntax** and constructs corresponding Python values. It **cannot infer** that the library requires `quantity` to be an integer from 1 to 5.

An explicit validation function:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class LoanRequest:
    book_id: str
    quantity: int


def parse_loan_request(value: object) -> LoanRequest:
    if not isinstance(value, dict):
        raise TypeError("Request must be a JSON object")

    book_id = value.get("book_id")
    quantity = value.get("quantity")

    if not isinstance(book_id, str) or not book_id.strip():
        raise ValueError("book_id must be a non-empty string")
    if type(quantity) is not int:
        raise TypeError("quantity must be an integer")
    if not 1 <= quantity <= 5:
        raise ValueError("quantity must be in [1, 5]")

    return LoanRequest(book_id=book_id, quantity=quantity)


assert parse_loan_request(
    {"book_id": "BK-127", "quantity": 3}
) == LoanRequest("BK-127", 3)
```

Using `type(quantity) is int` **rejects Booleans** as quantities, since Python has `isinstance(True, int) == True`. Some real-world validators offer **coercion mode** converting `"3"` to `3`; choosing to accept or reject strings is an explicit contract decision.

### 16.3. Type Conversion Is Not Always Validation

```python
assert int("3") == 3
```

Parsing a string to an integer makes sense in text form input. Yet if an API contract specifies a **JSON number**, silently coercing strings can hide client bugs and cause components to interpret payloads differently.

Decide explicitly:

- Does the system **reject** data of the wrong wire type?
- Or does it **normalize** documented input formats?
- If normalizing, are rules published and ambiguous edge cases tested?

Never let implicit language coercion decide an unstated business policy.

### 16.4. Validation Is Not Authorization

A `LoanRequest` with well-formed `bookId` and `quantity=2` can still be rejected if:

- The account lacks borrowing permission.
- The book does not exist or is retired.
- Not enough available copies remain.
- The user exceeds borrowing quotas.

These checks require consulting **authoritative state** and safe updates. They cannot be deduced from `string` and `number` types alone.

## 17. Data Crossing APIs, Databases, and Distributed Systems

### 17.1. Sending Data Across a Network

In-memory program types do not travel across a wire automatically with their objects. The sender must **serialize** data; the receiver must **parse and interpret** it per protocol.

Typical flow:

```text
Client constructs LoanRequest in client types
    |
    v
Serialize to JSON bytes
    |
    v
HTTP / network / proxy
    |
    v
Server parses JSON into runtime values
    |
    v
Validate schema and value ranges
    |
    v
Check permissions, inventory, and invariants
    |
    v
Commit transaction or return business error
```

Client types catch bugs **in analyzed client code**, yet the server must protect itself even when clients are buggy, outdated, modified, or untrusted.

### 17.2. A Schema Has Multiple Constraint Layers

For a book loan request:

| Layer | Condition to verify | Failure example |
| --- | --- | --- |
| Syntax | Payload is valid JSON. | Missing quotation mark. |
| Shape/schema | `bookId` is string; `quantity` is number. | `"quantity": "3"`. |
| Value range | Quantity is an integer from 1 to 5. | `"quantity": -2` or `3.5`. |
| Referential | `bookId` exists and is active. | Deleted book ID. |
| Authorization | Caller is permitted to borrow. | Suspended account. |
| Multi-record invariant | Do not create more loans than available copies. | Two requests both borrow the last copy. |
| Postcondition | Loan recorded and authoritative state updated consistently. | Inventory decremented without creating loan. |

A program accepted by a static type checker can still violate the bottom layers.

### 17.3. Databases Have Their Own Type Systems and Constraints

Relational databases define column types like integer, text, timestamp, and constraints such as:

```sql
CREATE TABLE loans (
    loan_id VARCHAR(32) PRIMARY KEY,
    book_id VARCHAR(32) NOT NULL,
    quantity INTEGER NOT NULL,
    CHECK (quantity BETWEEN 1 AND 5)
);
```

This is an illustrative schema. Databases validate **types/domains on write**, independently of application-language types. Different DBMSs have different coercion rules, strictness modes, and constraint timing.

**Never validate only in the UI.** A batch import, migration, or another service could write directly to the same database. Storage-layer constraints protect integrity even if upstream applications have bugs.

### 17.4. Valid Types Do Not Resolve Concurrency Races

Suppose two requests both send:

```json
{"bookId": "BK-127", "quantity": 1}
```

Both match the schema and are completely type-valid. If only one copy remains in stock, **checking inventory and creating the loan** must coordinate in a transaction or equivalent mechanism so both cannot succeed simultaneously.

This bug is **not** caused by bad data types; it is a bug in state synchronization and execution interleaving.

## 18. How Far Do Type-System Guarantees Reach?

A statically well-typed program holds a set of guarantees **under the checker's model and assumptions**. Strength varies by language and configuration.

### 18.1. Type Correctness Is Not Total Correctness

Consider:

```typescript
function discountedTotal(quantity: number, price: number): number {
  return quantity + price; // Type-valid; wrong if multiplication is needed.
}
```

The checker accepts adding two numbers to return a number. Yet if the rule is "total = quantity × price", the function is wrong.

Standard type systems do not prove:

- Correct business formulas.
- Optimal algorithm results.
- Termination on all inputs.
- Absence of race conditions.
- Absence of configuration or I/O failures.

### 18.2. Checkers May Need to Be Conservative

Suppose code manipulates highly dynamic structures. A static checker may **reject a program that runs safely in practice** because it lacks sufficient proof to verify it.

TypeScript example:

```typescript
function process(x: string | number): number {
  // Rejected unless x is proven to be number:
  // return x * 2;
  return typeof x === "number" ? x * 2 : Number(x) * 2;
}
```

The explicit check establishes the condition allowing numeric multiplication. Yet the `Number(x)` fallback can still yield `NaN` for non-numeric strings; the checker knows the result has type `number`, **not whether it is a valid finite number**.

### 18.3. Static Checking Can Have Escape Hatches

Some systems offer `any`, unchecked casts, native calls, reflection, or similar features. Escape hatches boost expressiveness while weakening guarantees if misused.

Evaluating program assurance requires checking:

1. Language type rules.
2. Unchecked or loosely checked regions.
3. Assumptions about external libraries and foreign code.
4. Actual runtime inputs.

### 18.4. Soundness: Avoid Using It as a Blanket Label

In language theory, **type soundness** is typically studied via formal theorems stating that well-typed programs never enter **a specific class of ill-typed states** under defined semantics.

Stating this requires specifying:

- Which language subset and operations are considered.
- What rules the type system enforces.
- What execution semantics apply.
- Exactly what "ill-typed error" means.

You cannot turn "the type system is sound" into "the program cannot crash, cannot have logic bugs, or cannot fail environmentally". A type theorem guarantees **only the properties it actually proves**.

### 18.5. Arbitrary Behavioral Properties Cannot Be Decided Automatically

In expressive languages, many questions about program behavior are undecidable by any general algorithm across all programs. Practical checkers therefore select a **tractable set of checkable properties**, sometimes allowing unsafe escape hatches or rejecting safe code lacking simple proofs.

That is why **type checking, static analysis, testing, and formal verification** complement one another, each with its own scope.

## 19. Type Checking Is Not "Strong vs. Weak" Typing

The terms **strong typing** and **weak typing** are used inconsistently across sources to refer to:

- Permissiveness of implicit conversions.
- Ability to operate on raw bits/memory without checks.
- Degree to which the type system blocks invalid representations.
- Checker strictness.

Because no single axis is universally agreed upon, **specify the exact mechanism** instead of labeling a language simply "strong" or "weak".

### 19.1. Addition Example Clarifying Differences

```python
# Python:
# 2 + "3" -> TypeError at runtime.
```

```javascript
// JavaScript:
const value = 2 + "3"; // "23" via coercion rules for +.
```

Both languages exhibit dynamic typing on many operations, yet **conversion rules** differ. Saying "Python is dynamically typed but strict about adding numbers and strings" is far more informative than "Python is stronger than JavaScript".

### 19.2. Coercion, Safety, and Early Detection Are Separate Questions

A language may:

- Check statically while allowing casts checked at runtime.
- Check dynamically while rejecting mixed-type operations.
- Perform implicit conversions under detailed rules.
- Offer optional static tools despite dynamic runtime execution.

**Accurate classification rests on actual language rules and tool configuration.**

## 20. Type Errors and Performance: Avoid Oversimplification

Beginners sometimes assume "statically typed is always faster than dynamically typed". That generalization is too broad.

Performance also depends on:

- Compiler quality and optimization passes.
- Data structures.
- Algorithms and asymptotic complexity.
- Memory allocation and garbage collection.
- Boxing/unboxing or representation conversion overhead.
- Runtime optimization of hot code (JIT).
- I/O, network, DB queries, and parallelism.

Static types supply helpful information for optimization, yet **do not guarantee** every statically typed program outruns every dynamically typed one.

### 20.1. Performance Bugs Can Occur in Well-Typed Programs

```python
def co_trung_cham(a: list[int]) -> bool:
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            if a[i] == a[j]:
                return True
    return False
```

The function is well-typed and functionally right, yet when no duplicates exist, comparisons grow as \(O(n^2)\).

Annotating `list[int]` does not turn an algorithm into \(O(n)\). Improving it requires a set/hash-table structure under appropriate assumptions.

### 20.2. Runtime Check Overhead Can Be Worth Paying

Validating JSON on request ingress takes CPU time, yet stops bad data before it penetrates core logic, causes obscure bugs, or corrupts state.

Optimizing performance does not mean deleting necessary checks. **Measure real workloads**, place validation at sensible boundaries, and avoid redundant re-checking once data is verified.

## 21. End-to-End Workflow from Source Code to Production Data

For a library management system, mechanisms can combine in sequence:

1. **Design data contracts:** `bookId` is a string, `quantity` is integer 1–5, caller must have borrowing privileges.
2. **Pre-run code checking:** run appropriate static checkers for TypeScript, Java, or annotated Python.
3. **Build and test:** run unit, integration, and boundary tests rather than trusting a "green build" alone.
4. **API ingress validation:** after parsing JSON, verify fields and value domains; never cast `unknown` to a typed object blindly.
5. **Business checks:** confirm book existence, account status, and allowed limits.
6. **Protect writes:** database transactions and constraints ensure final state never violates invariants.
7. **Operational monitoring:** log non-sensitive diagnostics, categorizing data bugs, code bugs, and environment failures to improve the system.

### 21.1. Division of Responsibilities

| Component | Question it answers well |
| --- | --- |
| Compiler/type checker | "Does known code use values according to declared type contracts?" |
| Runtime | "Does the actual object support the operation being executed?" |
| Schema validator | "Does this payload match the promised shape and value range?" |
| Business rules | "Do user and book satisfy lending eligibility?" |
| Database constraints/transactions | "Does persisted state stay consistent under concurrent operations?" |
| Tests and verification | "Does the implementation return expected results and preserve invariants on checked/proven cases?" |

Assigning responsibility to the right layer avoids two extremes: **blindly trusting the type checker**, or **abandoning static checks because runtime validation is still needed**.

### 21.2. Detecting Closer to the Source Makes Errors Easier to Explain

If `quantity` arrives as a string, the API can report immediately:

> "Field quantity must be an integer from 1 to 5."

That is far easier to debug than letting bad data enter a formula and fail with a string/number addition error far from the originating request.

Still, messages must remain accurate and secure: never log raw auth tokens or sensitive payloads merely to explain a type error.

## 22. Decision Table: Caught Before Running or at Runtime?

Consider concrete scenarios, assuming checkers are enabled and code is within checked scope.

| Scenario | Can static checking catch it? | Runtime checking or other steps |
| --- | --- | --- |
| Calling `double("3")` in TypeScript when parameter expects `number`. | **Yes**, normally flagged at the call site. | If JS is still emitted, runtime executes per JS rules or fails logically. |
| Calling `double("3")` in unannotated Python using `x * 2`. | No static type contract to analyze normally. | Runtime returns `"33"`; business tests catch the bug. |
| Calling `add_one("3")` in Python using `x + 1`. | Checker can warn **if** annotated or inferable. | `TypeError` when addition runs. |
| JSON `quantity` arrives as string in TypeScript server. | Checker only knows **static variable** types, not external JSON bytes. | Runtime validator catches it on ingress. |
| TypeScript accesses `title.toUpperCase()` on `string \| null` under strict null mode. | **Yes**, if null has not been narrowed away. | If bypassed via cast/unchecked code, fails at runtime. |
| Java casts `Object` holding `Integer` to `String`. | Cast may be valid at compile time. | `ClassCastException` when the cast runs. |
| Formula uses `quantity + price` instead of multiplication. | **Usually no**, since types are completely valid. | Tests/specs checking outputs catch it. |
| Two requests issue two loans for one copy. | Basic type systems do not model concurrent schedules. | DB constraints, concurrency tests, invariant checks. |
| Code has a syntax error. | Parser catches it before type checking or execution. | Does not require execution. |
| Input file does not exist. | Checker cannot know live filesystem state. | I/O operation reports failure at runtime. |

When analyzing, avoid saying "that error can **only** be caught at runtime" when custom validators or static analyzers could detect an issue earlier. **Detection timing depends on tooling, configuration, and pipeline design**, not just the language name.

### 22.1. Double Check: Type Error or Specification Error?

Consider:

```python
def double(x):
    return x * 2


assert double("3") == "33"
```

Under Python semantics, this is **valid** string repetition, not `TypeError`. Yet if the specification says "accept **integer book copies**, return double the integer", passing a string must be **rejected per contract** or handled per documented conversion rules.

Therefore:

\[
\text{Valid behavior per language}
\ \not\Rightarrow\
\text{Correct behavior per specification}.
\]

### 22.2. Triple Check: Where Did Bad Data Originate and Who Catches It?

Suppose a TypeScript client declares `quantity: number`, yet a user sends an HTTP request directly with `"quantity": "3"`. Distinguish:

1. TypeScript types protect **calls inside analyzed TypeScript code**.
2. HTTP carries no certificate proving payloads passed a checker.
3. The server must validate **actual values**, regardless of what language the client used.

This underpins the principle: **never trust external data merely because of sender-side type names or signatures**.

## 23. Choosing a Type-Checking Strategy for Project Needs

There is no rule that "every project must use the same approach". Evaluate key factors:

### 23.1. Codebase Size and Churn

In systems with thousands of call sites, static types catch callers using stale signatures after API changes. IDEs provide refactoring and navigation driven by type structure.

In a small exploratory data script, dynamic typing enables rapid iteration on unstable schemas. Yet once a script grows into a long-lived service, adding annotations, input validation, and regression tests pays off.

### 23.2. Fixed vs. Varying Data Structures

A public API with a stable schema benefits from types and schema-generated clients. A tool processing arbitrary JSON shapes may model ingress as `unknown` or dynamic trees, progressively validating nodes before use.

Data flexibility does not require abandoning checks: **keep types `unknown` at boundaries**, validate, and pass concrete types into core logic.

### 23.3. High-Consequence vs. Low-Consequence Failures

A demo printing numbers to a terminal has different failure costs than a payment or inventory service. For high-consequence workloads, combine:

- Expressive types capturing invariants where appropriate.
- Schema and range validation at boundaries.
- Property-based and edge-case tests.
- Database constraints and transactions.
- Monitoring/recovery for external failures.

Never treat type checking as the sole safeguard in high-reliability systems.

### 23.4. Gradual Adoption Path for Python

An existing Python project can:

1. Annotate critical **public interfaces**.
2. Add a static checker to CI with an appropriate strictness level.
3. Reduce unnecessary `Any` across business flows.
4. Validate JSON, files, and external service responses on ingress.
5. Separate pure calculation functions from I/O and side effects for easier testing.
6. Add tests for past bugs.

This is not "turning Python into Java"; it leverages **optional static analysis** while keeping Python's runtime behavior.

### 23.5. Pipelines Must Block Confirmed Errors

If a team relies on a static checker to catch bugs before release, ensure:

- The checker actually **runs** on the relevant code.
- Configuration does not silently ignore important errors.
- Build/CI is configured to **fail release** when selected error classes occur.
- Exceptions such as `Any`, casts, or warning suppressions are justified and reviewed.

You cannot claim a system is type-checked merely because a config file sits in the repo unused.

## 24. Common Misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| "Static typing means compiled; dynamic typing means interpreted." | Two distinct axes; Python uses bytecode, JVM uses JIT. | Separate type checkers from execution engines. |
| "Dynamic typing means no types." | Python objects have runtime types checked on operations. | Dynamic typing checks operations against actual values. |
| "Static typing prevents all runtime errors." | Nulls, casts, I/O, bounds, external data, and logic bugs remain. | State exact checker guarantees. |
| "Passing the type checker proves correctness." | Formulas and invariants can fail despite valid types. | Combine tests, specs, and constraints. |
| "Writing `quantity: int` in Python blocks strings automatically." | Annotations do not generate runtime parameter checks. | Use checkers and validation where needed. |
| "Type inference means dynamic typing." | Java `var` and TypeScript infer types statically. | Separate annotation syntax from check timing. |
| "TypeScript guarantees network JSON matches the schema." | TS types do not execute as runtime JSON validators. | Use `unknown` and runtime validation. |
| "`as Book` validates the object." | TS casts/assertions do not inspect fields at runtime. | Validate properties before use. |
| "`Any` gives the same guarantees as a concrete type." | `Any` permits unchecked operations. | Restrict `Any` and use `unknown` for untrusted data. |
| "A `number` is a non-negative integer." | Includes floats, negatives, and non-finite values. | Validate numeric domain explicitly. |
| "`None` or `null` equals 0." | Missing value and zero mean different things. | Represent and check them separately. |
| "Static typing always makes programs faster." | Performance depends on many layers, especially I/O and algorithms. | Benchmark realistic workloads. |
| "Without annotations, data cannot be validated." | Runtime has `isinstance`, schema validators, and domain checks. | Validate at appropriate boundaries. |
| "With annotations, tests are unnecessary." | Checkers do not know all business specs or environment conditions. | Test behavior and edge cases. |
| "Statically typed languages never check types dynamically." | Java checks downcasts and array writes at runtime. | Inspect each operation rather than labeling absolutely. |
| "Strong/weak typing has one universal definition." | Used inconsistently across criteria. | Specify exact coercion, checking, and safety rules. |
| "Late bug discovery is unique to dynamic typing." | External data, environment faults, and races fail late in static languages too. | Identify the layer responsible for detection. |
| "Coercing `"3"` to a number is always helpful." | Masks client contract violations and causes semantic drift. | Decide explicitly between normalizing and rejecting. |

## 25. Practice Exercises with Guided Solutions

### Exercise 1 — Distinguish Two Checking Mechanisms

Given two functions:

```typescript
function square(x: number): number {
  return x * x;
}

// square("4");
```

```python
def square(x):
    return x * x

# This call raises TypeError at runtime since both operands are str:
# square("4")
```

Identify which case is flagged as a type error and when.

**Guided solution:** In TypeScript with an active checker, `square("4")` mismatches parameter `number` and is flagged **before running**. In Python, `"4" * "4"` attempts multiplying two strings and raises `TypeError` if called with `"4"`. Note this differs from `"4" * 2`, which returns `"44"`. To verify the Python error in a test, assert that the exception is raised rather than asserting a return value.

**Fixing the Python test:**

```python
def square(x):
    return x * x

try:
    square("4")
except TypeError:
    pass
else:
    raise AssertionError("Expected TypeError")
```

This exercise shows why you must inspect **both operands' types** rather than guessing from the function name `square`.

### Exercise 2 — Valid Runtime, Wrong Business Logic

Consider:

```python
def double(x):
    return x * 2

result = double("3")
```

**Question:** What is `result`? Is `TypeError` raised? If business logic expects `int`, where is the bug?

**Answer:** `result == "33"` with no `TypeError`. Repeating a string twice is valid in Python. Yet the contract "book copies must be integer, returning double" is violated. Add a type/domain check at the start of the function or before calling it.

### Exercise 3 — Do Python Type Hints Check at Runtime?

```python
def return_as_int(x: int) -> int:
    return x

result = return_as_int("A")
```

**Answer:** Standard Python still returns `"A"` despite the `int` annotation. A static checker warns at the call site, yet annotations do not automatically raise `TypeError` when runtime simply returns the object.

### Exercise 4 — Java Type Inference

```java
var quantity = 3;
// quantity = "3";
```

**Question:** Why doesn't `var` make this variable dynamically typed?

**Answer:** The compiler infers `quantity` has static type `int`. Assigning a `String` fails compatibility and is rejected at compile time. **Omitting explicit type names** differs from **changing types arbitrarily at runtime**.

### Exercise 5 — Mistyped JSON in a TypeScript App

A TypeScript server has:

```typescript
type Request = { quantity: number };
```

Yet an HTTP client sends:

```json
{"quantity": "3"}
```

**Answer:** `Request` only describes a contract inside TypeScript source code; it does not validate external JSON. The server should parse into an untrusted `unknown` value, validate `quantity` as a valid integer, and only then treat it as `Request`. A bare cast leaves the runtime value as a string.

### Exercise 6 — Unions and Narrowing

Given:

```typescript
function title(x: string | null): string {
  // return x.toUpperCase();
  return x === null ? "Missing" : x.toUpperCase();
}
```

**Question:** Why is the commented return rejected by the checker under strict null mode?

**Answer:** `x` might be `null`, which does not support `toUpperCase`. The `x === null` branch proves to the checker that `x` is `string` on the remaining path.

### Exercise 7 — `unknown` or `any`?

A function receives unvalidated JSON values. Should TypeScript declare `unknown` or `any` to force callers to validate before use?

**Answer:** `unknown` is better. It represents "type not yet known" while requiring checks/narrowing before specific operations. `any` skips checks and lets bad data propagate unchecked.

### Exercise 8 — Java Runtime Cast

```java
Object value = Integer.valueOf(7);
// String s = (String) value;
```

**Question:** Why does the cast pass static checking yet fail at runtime?

**Answer:** Static type `Object` does not determine the concrete runtime class, and casting to `String` is syntactically/statically allowed pending runtime check. Because the actual object is an `Integer`, the cast fails with `ClassCastException`.

### Exercise 9 — Right Types, Wrong Formula

```typescript
function total(qty: number, price: number): number {
  return qty + price;
}
```

If the specification is "total = quantity × unit price", will the checker catch the error?

**Answer:** In standard type systems, normally no: adding two `number`s returns `number`, matching the type signature. Tests are needed—e.g., `qty=3`, `price=120000` expects `360000`, whereas the function returns `120003`.

### Exercise 10 — `0` Differs from Absent Value

An app stores remaining book copies. Choose a return type for a lookup where inventory might **not yet be counted**.

**Guided solution:** Use a type representing both integer and unknown state, such as Python `int | None` or TypeScript `number | null`, checking `0` distinctly. Avoid `value or default` in Python, since `0` would be overwritten by the default.

### Exercise 11 — No Type Error, Yet a Race Condition

Two loan requests for the same book both send valid `quantity=1`. Only one copy remains in stock. Why could two loans still be created?

**Guided solution:** The bug lies in **the ordering of checking and updating shared state**, not in the type of `quantity`. Transactional/atomic updates protecting the invariant are needed, along with concurrency tests.

### Exercise 12 — At Which Stage Is the Error Caught?

Classify each example:

1. Missing `:` in a Python `if` statement.
2. Calling a Java method with an incompatible parameter type visible to the compiler.
3. Python calling `len(3)`.
4. A checker-approved program returning the wrong loan fee.
5. Server failing to connect to the DB.

**Guided answer:** (1) parser/syntax; (2) static/compile-time type check; (3) `TypeError` when the call runs; (4) logic testing, specification, or verification; (5) I/O/runtime. Specialized tools may catch some earlier, yet do not lump every error into "type errors".

### Exercise 13 — Generics Preserve Type Relationships

Consider:

```typescript
function first<T>(items: T[]): T | undefined {
  return items[0];
}
```

**Question:** What does generics offer over a function returning `any`?

**Answer:** The checker tracks that the returned element shares the input array's element type, while `undefined` expresses the empty-array case. `any` discards type info and hides invalid downstream uses.

### Exercise 14 — Python Validator and Booleans

Why isn't this check strict enough for `quantity`?

```python
def valid(quantity):
    return isinstance(quantity, int) and quantity >= 0

assert valid(True) is True
```

**Answer:** `bool` subclasses `int` in Python, so `True` behaves like integer 1. If a JSON contract requires an integer rather than a Boolean, use `type(quantity) is int` alongside range checks.

### Exercise 15 — Type Checkers Can Reject Programs That Run Today

A TypeScript checker sees `x: string | number`. Currently, tests only pass numbers. Why might the checker reject `x.toFixed(2)`?

**Answer:** The signature permits strings as well, not only the values tests happened to supply. The checker requires proof that `x` is a number at the call site. Add a `typeof x === "number"` guard or tighten the signature if only numbers are allowed.

### Exercise 16 — From Types to Database Invariants

A table stores `quantity INTEGER NOT NULL` while business rules require 1–5. What constraint is missing?

**Guided solution:** Add a range constraint such as `CHECK (quantity BETWEEN 1 AND 5)` in a supporting DBMS; validate at the API for clear error messages; enforce cross-table and concurrency invariants via appropriate transactions/constraints.

### Exercise 17 — Validation Layers for a Loan Request

Order these steps: check authorization, parse JSON, check `quantity` type, create loan record, check authoritative inventory, validate quantity bounds.

**Guided solution:** parse JSON → check shape/types → check value bounds → verify authorization and authoritative inventory → commit transactionally → return result. Under concurrency, an early inventory read is insufficient: the write step must enforce the invariant.

### Exercise 18 — Limits of "Strong Typing"

Someone claims: "Python is strongly typed so it never has type errors, and Java is statically typed so it never has runtime errors." Point out at least two flaws.

**Answer:** Python can raise `TypeError` at runtime, e.g., `3 + "4"`. Java can throw `ClassCastException`, `NullPointerException`, or I/O errors at runtime. "Strong typing" has multiple definitions; specify exact **conversion/checking rules** and **prevented error classes** instead.

## 26. Checklist for Choosing or Evaluating a Type-Checking Strategy

| Question | Passing criterion |
| --- | --- |
| Are function type contracts clear? | Parameter types, return types, and absence cases are explicit. |
| Are static and dynamic checking distinguished? | Accurately identifies pre-run checker analysis vs. runtime checks. |
| Are types separated from execution mechanism? | Does not infer type checking solely from "bytecode", "JIT", or "compiled". |
| Are inferred vs. explicit types clear? | Understands inference can still be statically checked. |
| Is the checker actually executed? | Tooling, scope, strictness, and CI error-blocking policy are active. |
| Are `Any`, casts, or suppressions controlled? | Usage is justified and assurance impact is understood. |
| Are missing values modeled properly? | Distinguishes `null`/`None` from `0` or empty string. |
| Are unions narrowed before use? | Branches guard operations not supported by all member types. |
| Do generics preserve needed relationships? | Avoids erasing info with unnecessary `Any`. |
| Is external data validated at runtime? | Parses and validates fields, types, and ranges before processing. |
| Are implicit coercions governed? | Clear conversion policy avoids accepting malformed data silently. |
| Are non-type business rules covered? | Validation, tests, and invariants enforce domain rules. |
| Are concurrency and transactions handled? | Contention is controlled at the authoritative state store. |
| Is behavior tested? | Tests cover right outputs, boundary cases, and environment failures. |
| Are errors categorized in logs? | Separates syntax, type, validation, auth, business, and I/O errors. |
| Is sensitive data protected? | Avoids leaking tokens or private payloads in error messages. |
| Is real performance measured? | Does not assume "static is faster" from language labels alone. |

## 27. Summary

**Static type checking** analyzes code before executing checked paths, using declarations, inference, and type rules to prevent many mismatched operations. **Dynamic type checking** inspects actual objects and operations during execution, offering flexibility while potentially revealing bugs only when specific paths run.

Key takeaways:

- **Static/dynamic differs from compiled/interpreted.** Java, TypeScript, Python, and JavaScript use varied execution pipelines; type checking is not determined merely by bytecode or JIT presence.
- **Type inference differs from dynamic typing.** Java `var` and TypeScript inference remain statically checked.
- **Python annotations do not validate at runtime.** Early detection needs a static checker; external data protection requires actual runtime validators.
- **TypeScript does not validate JSON automatically.** `LoanRequest` types and `as` casts do not replace inspecting payload shape, field types, and ranges.
- **Statically typed languages still check at runtime.** Java can hit cast, null, index, and I/O errors; TypeScript compiled to JavaScript runs under JavaScript's runtime semantics.
- **Not every error is a type error.** Wrong formulas, negative inventory, or two requests borrowing the last copy can occur with perfectly typed data.
- **Best assurance comes from layered defense.** Static checking, runtime validation, testing, database constraints, and concurrency control reinforce one another.

Whenever a bug arises, ask: **"Is this a syntax, type, value, or business error? Which tool has enough information to detect it? Can it be caught before running, or does it require inspecting actual values and state? And how do we block it at the earliest boundary while preserving the contract?"** Answering those questions helps you choose effective checking tools and build trustworthy software rather than relying on simplistic "static" or "dynamic" labels.
