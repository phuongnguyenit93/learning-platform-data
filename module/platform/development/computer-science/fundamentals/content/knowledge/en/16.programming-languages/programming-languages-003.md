# Data Types and the Role of Type Systems

A program receives two values `"12"` and `"3"` and performs `+`. Is the result **15**, or the string **"123"**? The answer depends on **data types**, the language's rules, and the chosen operation.

In another application, a function expects a **user ID** but is passed a **monetary amount**. Both happen to be integers, so the program may run while still breaking business logic. Conversely, an appropriately designed type system can catch mixing up those two kinds of data before the program processes real requests.

A **data type** specifies which domain a value belongs to and which operations it can participate in with what semantics. A **type system** is a set of rules used to classify expressions, variables, functions, and ways of combining them; the system can help detect invalid operations, guide how programs are compiled or executed, document interfaces, and support reasoning about correctness.

In the *Programming Languages* chapter of Computer Science Fundamentals, this topic connects information representation, logic, function specifications, algorithms, data structures, operating systems, networks, and databases. This lesson distinguishes **values from representations**, **static types from dynamic types**, **types from business contracts**, and clarifies which errors a type system can and cannot rule out.

## 1. What Is a Data Type?

Consider three values:

```text
42
"42"
True
```

In a language like Python, they belong to `int`, `str`, and `bool` respectively. They may look similar in certain contexts, yet do not share the same meaning:

- `42` is an integer and can participate in arithmetic addition.
- `"42"` is a two-character string and can be concatenated with another string.
- `True` is a logical value; although `bool` in Python is a subclass of `int` for historical language reasons, when modeling business logic, **truth/falsity** should not be conflated with quantities.

One conceptual way to describe it:

\[
\text{Type} \approx \text{value domain} + \text{meaningful operations} + \text{usage rules}.
\]

For example, with the Boolean type:

\[
\mathrm{Bool}=\{\mathrm{false},\mathrm{true}\}.
\]

Operations `NOT`, `AND`, and `OR` are defined by Boolean logic. Taking "the square root of `true`" makes no sense in a standard Boolean model, even if a specific language allows converting Booleans to numbers.

### A Type Is More Than Byte Size

Two values can both be stored in 32 bits yet have **different semantics**: one is a signed integer, the other an RGBA color or a bitmask. Conversely, the same conceptual `Integer` type can be represented using 32 bits, 64 bits, or arbitrary precision.

Therefore, we must distinguish:

1. **Abstract values:** the number 42, string `"42"`, timestamp, identifier.
2. **Types and operation rules:** addition, string concatenation, comparison, lookup.
3. **Machine representations:** bits, addresses, object headers, pointers, or data structures.

A useful type system lets programmers work at the **semantic** level without manually interpreting every bit sequence at each step.

### Types vs. Valid Business Domains

The `int` type includes negative numbers in many languages. Yet if `quantity` represents item count, correctness may also require:

\[
\mathrm{quantity}\in\mathbb Z,\qquad \mathrm{quantity}\ge0.
\]

The condition `quantity >= 0` **is not automatically guaranteed** merely by declaring `quantity: int`. Protecting this domain requires input validation, stronger constrained types, or an appropriate verification mechanism.

**Core message:** data types define **which classes of values and operations can be expressed**, but do not automatically encompass every business rule.

## 2. Common Categories of Data Types

There is no single taxonomy shared across all languages, but several categories appear very frequently.

| Category | Examples | Primary meaning |
| --- | --- | --- |
| Integers | `int`, `int32`, `uint64`, `BigInt` | Counting, indices, quantities, and integer arithmetic |
| Approximate real numbers | `float`, `double` | Approximate calculations and continuous quantities |
| Decimal numbers | `Decimal` or `DECIMAL(p,s)` | Decimal values with specified semantics/precision |
| Boolean | `bool`, `boolean` | True/false conditions |
| Characters and strings | `char`, `string`, `str` | Text and character data |
| Sequences / arrays | `Array[T]`, `list[T]` | Multiple ordered elements |
| Records / structs | `Record`, `struct`, `dataclass` | Grouping fields with distinct meanings |
| Sets and maps | `Set[T]`, `Map[K,V]` | Distinct elements or key-based lookup |
| Enumerations | `enum` | A finite set of named cases |
| Functions | `(A) -> B` | Callable value taking input `A` and returning `B` |
| Option / Result types | `Option[T]`, `Result[T,E]` | Expressing presence/absence of value, success/failure |

These types may be **built-in types**, library types, or programmer-defined types depending on the language.

### Primitive vs. Composite Types

In many languages, types such as integers or Booleans are treated as **primitive**. **Composite** types combine other components, for instance:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: float
    y: float


p = Point(2.0, 3.0)
```

`Point` is a data type describing a planar point with two coordinates. Depending on the specification, we can add operations for distance, vector addition, or finiteness checks. The `frozen=True` flag on `dataclass` prevents normal field reassignment, yet **does not prove every nested object inside is immutable** if fields hold mutable structures.

### Parameterized Types

`list[int]` describes a list whose elements are expected to be integers; `dict[str, int]` describes a mapping from strings to integers in Python's type-hint system.

```python
ages: dict[str, int] = {"Lan": 21, "Minh": 24}
scores: list[float] = [7.5, 8.25, 9.0]
```

In standard Python, **annotations do not automatically check every element at runtime**. A static type checker can catch inserting a string into `list[int]` in analyzed code, yet the running program can still receive invalid data unless properly validated.

## 3. How Do Values, Variables, Expressions, and Types Relate?

In a programming language, we write **expressions** to produce or compute values and use **variables/names** to refer to values or storage locations.

```python
x = 10
y = 20
z = x + y
```

Here:

- `10` and `20` are integer literals.
- `x` and `y` are names.
- `x + y` is an expression.
- `z` receives the value 30 upon execution.

In Python, the type of the **value object at runtime** is crucial, and a name can be rebound to refer to an object of another type:

```python
value = 10
value = "ten"
```

In Java, a local variable declared `int value` has a **static type** enforced by the language; an arbitrary string cannot be assigned to that variable:

```java
int value = 10;
// value = "ten";  // Compile error due to incompatible types.
```

### Type of an Expression

A type system can assign a type to an expression based on **component types** and operator rules. For instance, in a language with integer addition:

\[
\frac{\Gamma\vdash e_1:\mathrm{Int}
\qquad\Gamma\vdash e_2:\mathrm{Int}}
{\Gamma\vdash e_1+e_2:\mathrm{Int}}.
\]

The symbol `\Gamma` denotes the type environment holding type information about names in scope; `\Gamma \vdash e:T` means "in environment `\Gamma`, expression `e` is assigned type `T`".

This rule states that two integer expressions can be added to yield an integer expression in the **chosen language model**. It does **not** guarantee the sum fits within a machine's finite integer range if the language permits overflow.

Similarly, a type system often has a rule:

\[
\frac{\Gamma\vdash condition:\mathrm{Bool}}
{\text{may use }condition\text{ as a branching condition}}.
\]

Yet not every language requires conditions to have an explicit Boolean type. In Python, `if` conditions use **truthiness** rules; for example, an empty list counts as false and a non-empty list counts as true. That belongs to Python's semantics, not a universal law across languages.

## 4. What Does a Type System Do for a Program?

A **type system** is a set of rules specifying which expressions and operations are valid in a language model. Depending on the language, rules may be enforced **before execution, during execution, or both**.

### Role 1 — Catching a Class of Invalid Operations Early

```typescript
function double(value: number): number {
  return value * 2;
}

double(5);       // Valid under type checking.
// double("5");  // TypeScript checker reports an error.
```

TypeScript can warn at type-check time because a string does not match parameter `number`. When compiled to JavaScript and executed in an environment receiving untrusted data, **type annotations do not exist as automatic runtime input filters**; the program still needs to validate external inputs.

### Role 2 — Documenting Interface Expectations

A function declaration:

```python
def format_temperature(celsius: float) -> str:
    return f"{celsius:.1f} °C"
```

informs readers that the expected input is a numeric value and the output is a string. This serves as structured documentation usable by IDEs, type checkers, and autocomplete tools.

### Role 3 — Supporting Correctness Reasoning

If we have checked that `render` returns `str` and `send` accepts `str`, we can rule out certain type-mismatch calls across fully checked code paths.

However, the type system **does not automatically prove** that the rendered string has the right content or that the recipient address is accurate. That belongs to **behavioral contracts and business correctness**.

### Role 4 — Assisting Representation and Optimization

In compiled languages, type information helps choose CPU instructions, data sizes, memory layouts, calling conventions, and optimizing transformations.

For instance, adding two fixed-width integers can use a single CPU instruction rather than arbitrary-precision object dispatch. Yet **types alone do not determine overall performance**: caches, allocators, compilers, I/O, and algorithms still have major impact.

### A Type System Does Not Prove Everything

| Bug | Can a mainstream type system catch it? | What else is needed? |
| --- | --- | --- |
| Passing a string to a function expecting an integer | Usually yes, if statically checked without escape hatches | Boundary validation for external data |
| Accessing a value that might be `None`/`null` | Possibly, with null-aware types and checks | Branch handling for absence |
| Negative quantity despite `int` annotation | No, from plain `int` alone | Validation, refined types, or proofs |
| Division by zero | Not ruled out solely by `float`/`int` | Preconditions or denominator checks |
| Infinite loops | Typically no | Termination arguments, bounds, or verification tools |
| Querying the right user's data | No | Authorization, tests, and business specs |
| `int32` overflow | Depends on language, not from `int32` types alone | Overflow checks, wider types, or range analysis |

**Conclusion:** types are a valuable layer of protection and a language for expressing contracts, not a substitute for testing, security, data validation, and algorithm proofs.

## 5. Static Type Checking vs. Dynamic Type Checking

One of the most important distinctions among languages is **when and how type rules are checked**.

**Static type checking** analyzes a program before it executes, based on declarations, inference, or known constraints. **Dynamic type checking** verifies constraints when the program operates on concrete values at runtime.

### Static Checking Example in Java

```java
static int add(int a, int b) {
    return a + b;
}

int answer = add(2, 3);       // Valid.
// int bad = add("2", 3);      // Type error.
```

Passing a string instead of an integer can be caught **before running the program**. However, `int` in Java is fixed-width and addition can overflow under defined semantics; static types do not prevent overflow by default.

### Dynamic Checking Example in Python

```python
def add(a, b):
    return a + b


print(add(2, 3))         # 5
print(add("2", "3"))     # "23"

try:
    print(add("2", 3))
except TypeError:
    print("Cannot add these two values under Python rules")
```

`add` places no static type constraint on its parameters, yet when `a + b` executes, Python applies addition rules for the actual objects. Not every combination of types is valid.

### Python Type Hints: Combining Both Perspectives

```python
def add_numbers(a: int, b: int) -> int:
    return a + b


print(add_numbers(2, 3))       # 5
# Static type checkers can flag the next line:
print(add_numbers("2", 3))     # At runtime: TypeError
```

Annotations support tools like mypy or Pyright when run and properly configured; **Python does not reject a call merely because annotations mismatch at call time**. In this example, the runtime error arises when executing `str + int`.

### Compiled vs. Interpreted Is an Orthogonal Axis

Do not equate:

- **Static typing** with "always compiled to native machine code".
- **Dynamic typing** with "always executed by an interpreter".

A language can compile to bytecode, compile on demand at runtime, or use a JIT regardless of its type policy. **TypeScript** checks types statically and emits JavaScript with different runtime type behavior; **Python** can be analyzed statically by external tools; **Java** compiles to bytecode yet still performs runtime type checks on various operations.

### Comparison Table

| Feature | Static checking | Dynamic checking |
| --- | --- | --- |
| Primary timing | Before running the analyzed code | When operating on values at runtime |
| Available information | Declarations, inference, expression structure | Actual runtime values and types |
| Key strengths | Catches many bugs early; aids IDEs and refactoring | Flexible when code handles varied data shapes |
| Limitations | Cannot know all runtime data; can accept wrong business logic | A buggy branch may surface only when executed |
| Can they be combined? | Yes | Yes |

**There is no guarantee that "statically typed languages have no runtime errors."** Out-of-bounds indexing, division by zero, file errors, network exceptions, and logic bugs can still occur.

## 6. "Strong Typing", "Weak Typing", and Terminological Ambiguity

The terms **strong typing** and **weak typing** are widely used, yet **no single definition is applied consistently across all literature and communities**.

Some use "strong typing" to mean a language **does not implicitly convert between loosely related types**; others emphasize preventing operations outside declared types, memory safety, or semantic consistency.

Instead of relying on vague labels, ask specific questions:

1. Does the language perform **implicit type conversions**? When?
2. Can code **reinterpret bits** or cast without checks?
3. Are type checks performed **before or during execution**?
4. Can code **bypass the type system**, e.g., via unsafe casts or FFI?
5. When an operation is invalid, does the language error, coerce, or exhibit other behavior?

### JavaScript Example with the `+` Operator

```javascript
console.log(2 + 3);       // 5
console.log("2" + 3);     // "23"
console.log("2" - 1);     // 1
```

In JavaScript, operators have different conversion rules: `+` can concatenate strings, while `-` attempts to convert operands to numbers under ECMAScript rules. That does not make JavaScript an "untyped language"; types and conversions are still strictly defined in ECMAScript semantics.

### Explicit Type Conversion

```python
raw_quantity = "12"
quantity = int(raw_quantity)
total = quantity * 3

print(total)  # 36
```

Calling `int("12")` expresses the programmer's explicit decision that the string should be parsed as an integer. If the input is `"twelve"`, conversion fails and raises `ValueError`.

**Key takeaway:** state precisely "this language implicitly converts strings to numbers in operation X" rather than relying on ambiguous "strong/weak" labels.

## 7. Casting, Conversion, and Information-Loss Bugs

A type conversion does not always preserve mathematical value or business meaning.

### String to Number

```python
print(int("0042"))   # 42
print(float("0.5"))  # 0.5
```

The input `"0042"` has four characters, yet the integer 42 drops the **leading zeros**. For postal codes, SKUs, or account IDs, converting to an integer can be a **design bug** because they are identifiers, not arithmetic quantities.

### Floating-Point to Integer

```python
print(int(3.9))     # 3
print(int(-3.9))    # -3
```

In Python, `int` on a finite float truncates the fractional part **toward zero**, rather than rounding to the nearest integer. This differs from `math.floor` on negative numbers.

### Large Integer to Floating-Point

```python
x = 2**53 + 1
y = float(x)

print(x)           # 9007199254740993
print(y)           # 9007199254740992.0 on standard binary64
print(int(y) == x) # False
```

IEEE binary64 floats have **53 bits of significand precision**, so they cannot represent every large integer exactly. A conversion that succeeds without throwing an error **does not mean no information was lost**.

### Careful Casting in C

```c
double value = 3.9;
int result = (int)value;  /* 3 if the result fits in int */
```

In C, converting a floating-point number to an integer **truncates the fractional part toward zero** if the integer part is representable in the target type. If the value overflows the target range or is NaN/infinity, behavior is not guaranteed to be simple truncation; casts cannot handle arbitrary inputs safely.

### Casting Never Makes a Wrong Value Right

A program receiving money in **whole dollars** while an API expects **cents** may use `int` for both; calling `int(...)` does not fix the unit mismatch. Unit conversion and rounding rules based on **data meaning** are required.

## 8. Type Inference and Type Annotations

**Type inference** means the system deduces certain types from context without requiring the programmer to write every type explicitly.

In TypeScript:

```typescript
let score = 10;          // Inferred as number.
score = 20;              // Valid.
// score = "twenty";     // Type-check error.

const message = "done";  // May get literal type "done" depending on context.
```

In Java:

```java
var count = 10;          // Local variable statically inferred as int.
count = 20;
// count = "twenty";     // Invalid.
```

`var` in Java does not make the variable **dynamically typed**; its type is still statically determined from the initializer, subject to `var` syntax constraints.

### Inference Does Not Mean Checking Real Runtime Values

TypeScript can infer `number` from `let score = 10` before execution. Yet if a function receives JSON over the network, the type system cannot guarantee the JSON matches simply because a developer adds a type annotation:

```typescript
type User = { id: number; name: string };

const raw: unknown = JSON.parse('{"id": "not-a-number", "name": "Lan"}');
// Cannot use raw as User without checking or proving its shape.
```

The `unknown` type forces the programmer to **narrow or validate** before accessing properties as a concrete type in TypeScript. Using a type assertion to tell TypeScript to trust the data as `User` without checking can hide bugs.

### When Should Types Be Written Explicitly?

Inference is convenient for obvious local variables, whereas public annotations often help by:

- Letting API callers know the contract without reading the implementation.
- Helping type checkers catch unintended signature changes.
- Keeping module boundaries stable as function bodies are refactored.
- Fully specifying ambiguous or multi-shape types.

Do not clutter every local variable with verbose annotations just to "look strict"; the goal is to **express intent accurately** and eliminate guesswork.

## 9. Nominal Typing vs. Structural Typing

Suppose two records both have numeric `x` and `y` fields. Are they considered the same type? The answer depends on the language's **type compatibility rules**.

### Nominal Typing — Compatibility by Name/Declaration

In a **nominal** model, type relationships depend on declared type identity or explicit inheritance/implementation declarations.

Java example:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

final class Size {
    final int x;
    final int y;

    Size(int x, int y) {
        this.x = x;
        this.y = y;
    }
}
```

`Point` and `Size` have identical fields yet **are not the same Java type**. Passing a `Size` where a `Point` is expected is invalid despite matching field shapes.

This helps when **two concepts look structurally alike yet differ in meaning**, such as coordinates versus dimensions.

### Structural Typing — Compatibility by Structure

In a **structural** model, a value is compatible if it possesses the members required by the context, subject to the type system's detailed rules.

TypeScript example:

```typescript
type HasXY = {
  x: number;
  y: number;
};

type Point = { x: number; y: number; label: string };

function lengthFromOrigin(p: HasXY): number {
  return Math.hypot(p.x, p.y);
}

const point: Point = { x: 3, y: 4, label: "A" };
console.log(lengthFromOrigin(point)); // 5
```

`Point` has more fields than `HasXY`, yet provides every field the function needs. This is an example of **structural compatibility**; note that TypeScript also applies specific rules such as **excess property checking** on fresh object literals, so you should not generalize that "any object with extra fields is valid in every syntactic form".

### Python Protocol

```python
from typing import Protocol


class HasArea(Protocol):
    def area(self) -> float: ...


def report_area(shape: HasArea) -> str:
    return f"{shape.area():.2f}"


class Rectangle:
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height

    def area(self) -> float:
        return self.width * self.height


print(report_area(Rectangle(3.0, 4.0)))  # "12.00"
```

`Rectangle` does not need to inherit from `HasArea` for a **Protocol-aware static type checker** to consider it compatible. Yet `Protocol` does not prove that area is non-negative or geometrically sound; it only expresses structural requirements at the type level.

### When to Choose Which?

| Need | Type relationship to consider |
| --- | --- |
| Two concepts look alike yet must not be mixed up | Nominal/newtype or dedicated domain type |
| Function only needs a small set of operations | Structural interface/Protocol |
| Public API needs a tight contract | Named type paired with behavioral specification |
| Interoperability with objects from many libraries | Structural typing reduces coupling to class identity |

**Nominal vs. structural typing** governs **compatibility rules**; it does not determine algorithms or execution speed.

## 10. Subtyping and Substitutability

Type `S` is a **subtype** of `T`, written `S <: T`, if under the type system's relation, a value of `S` can be used anywhere `T` is expected while remaining valid for all allowed operations.

Example of an API handling drawable objects:

```typescript
interface Drawable {
  draw(): void;
}

class Circle implements Drawable {
  draw(): void {
    console.log("Drawing a circle");
  }
}

function render(item: Drawable): void {
  item.draw();
}

render(new Circle());
```

`render` only needs to know that the value provides `draw`, without knowing how `Circle` stores its radius or performs graphics rendering.

### Substitutability Goes Beyond Signatures

In object-oriented design, the **Liskov Substitution Principle (LSP)** emphasizes that a substitute implementation must preserve the **behaviors that users of the base type are entitled to expect**.

Suppose `BankAccount.withdraw(amount)` promises: if the balance suffices and the amount is positive, withdrawal succeeds and balance decreases by exactly `amount`. A subclass with the exact same signature that **silently deducts an unannounced 10% fee** violates that contract.

Therefore, distinguish:

- **Declarative type compatibility:** compiler/type checker accepts passing the value.
- **Behavioral compatibility:** preconditions, postconditions, state, errors, and effects are preserved.

A mainstream type system helps with the first, yet normally **cannot fully prove the second**.

### Subtyping Does Not Mean "Has More Fields" in Every Language

Some languages require explicit `extends`/`implements` declarations; others use structural compatibility. Additional rules govern **methods, mutable fields, generics, overloading, and nullability**.

Hence, do not apply a naive rule "having all required field names implies subtyping" universally across languages.

## 11. Polymorphism and Generics: One Algorithm for Many Types

**Polymorphism** is the ability of an expression, function, or interface to work with values of multiple types under defined rules.

Common forms include:

1. **Ad-hoc polymorphism:** one operation name having different implementations per type, such as overloading or traits/typeclasses.
2. **Subtype polymorphism:** operating on values through a shared base type or interface.
3. **Parametric polymorphism:** writing a function or data structure parameterized by one or more types.

### Generics Preserve Type Relationships Between Inputs and Outputs

```python
from typing import TypeVar

T = TypeVar("T")


def first(items: list[T]) -> T:
    if not items:
        raise ValueError("Empty list")
    return items[0]
```

A static type checker understands that if `items` is `list[str]`, the result is `str`; if `items` is `list[int]`, the result is `int`.

```python
names: list[str] = ["Lan", "Minh"]
first_name = first(names)  # Statically inferred as str during type checking.
```

You do not need separate `first_int` and `first_str` functions just to retain the type link.

### Generic Type of a Pair Swap

```typescript
function pairSwap<A, B>(pair: [A, B]): [B, A] {
  return [pair[1], pair[0]];
}

const result = pairSwap([42, "hello"]);
// Inferred type under generics: [string, number].
```

The function captures the **swapped relationship between the two types**, rather than merely declaring "accepts anything and returns anything".

### Limits of Generic Types When Specific Operations Are Needed

A generic **sorting** function cannot assume every type `T` has a meaningful comparison order. It must take a comparator or constrain `T` with an interface/trait providing comparison.

```python
from collections.abc import Callable


def sort_by_key(items: list[T], key: Callable[[T], int]) -> list[T]:
    return sorted(items, key=key)
```

In this example, the function does not need to know whether `T` itself is a number or string; it requires a `key` mapping each element to an integer for sorting. **Correctness of the ordering** still depends on whether `key` reflects business requirements.

### Generics Do Not Mandate a Single Machine Implementation

Some languages/generic systems use **type erasure**, while others generate specialized versions per concrete type (*monomorphization*) or use runtime metadata. Machine code size and runtime cost may differ, yet the concept of **one algorithm working across types while preserving type relationships** remains the same.

## 12. Variance: Why Mutable Containers Need Strict Rules

**Variance** describes subtyping relationships between **parameterized types**. For instance, if `Dog` is a subtype of `Animal`, is `List[Dog]` a subtype of `List[Animal]`?

If a list allows **inserting new elements**, unconditional substitutability can introduce bugs:

```text
dogs: List[Dog]

If dogs could be used as List[Animal],
a caller could append(Cat) to that list.

Yet dogs was originally expected to hold only Dog.
```

The issue is that **writability** alters how a container may be substituted. Consequently, many type systems treat mutable collections as **invariant** in their type parameter, or enforce special checks.

### Read-Only Data Can Be More Flexible

If an interface only allows **reading** `Animal` without adding or removing elements, providing a data source containing only `Dog` can be type-safe under appropriate assumptions.

Example:

```python
from collections.abc import Sequence


class Animal:
    def speak(self) -> str:
        return "..."


class Dog(Animal):
    def speak(self) -> str:
        return "woof"


def hear_all(animals: Sequence[Animal]) -> list[str]:
    return [animal.speak() for animal in animals]


dogs: list[Dog] = [Dog(), Dog()]
print(hear_all(dogs))  # ['woof', 'woof']
```

In Python's type-hint system, `Sequence` is a read interface with appropriate covariance rules; mutable `list` is treated as invariant when checking subtype relationships among `list[T]`. Exact rules vary by language, so do not assume every generic container is automatically covariant.

### "Input" and "Output" Intuition

A classic rule of thumb:

- **Producers** that only return `T` can permit **covariance** under suitable conditions.
- **Consumers** that only accept `T` can permit **contravariance**.
- **Read-write containers** usually require stricter restrictions (invariance).

This is a type principle; applying it properly to a specific API also requires checking **mutability, overloading, function parameter types, and language rules**.

## 13. Product Types, Sum Types, and State Modeling

A type system is also a **language for designing data models**, not just a tool to catch bad additions.

### Product Types: Combining Multiple Pieces of Information

A record type:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    user_id: int
    name: str
    active: bool
```

combines three components. Mathematically, it resembles a **Cartesian product**:

\[
\mathrm{User}\subseteq\mathrm{Int}\times\mathrm{String}\times\mathrm{Bool},
\]

noting that the application may impose extra constraints like `user_id>0` and non-empty names. A plain `dataclass` does not automatically validate those constraints.

### Sum Types: One of Several Distinct Cases

Suppose a user lookup has three outcomes:

1. User found.
2. Not found.
3. Storage system error.

Returning just `"error"` or `None` can conflate distinct states. A **sum type / tagged union** expresses each case explicitly:

```typescript
type FindUserResult =
  | { kind: "found"; user: { id: number; name: string } }
  | { kind: "not_found" }
  | { kind: "storage_error"; message: string };

function displayResult(result: FindUserResult): string {
  switch (result.kind) {
    case "found":
      return result.user.name;
    case "not_found":
      return "Not found";
    case "storage_error":
      return "Storage error: " + result.message;
  }
}
```

The `kind` field is a **discriminant/tag** enabling the type checker to narrow the type in each branch. In fully type-checked TypeScript, `result` in the `"found"` branch is known to have `user`; the `"not_found"` branch does not have it.

### Ruling Out Invalid States Through Type Design

An error-prone model:

```text
success: boolean
data: User | null
error: string | null
```

allows confusing combinations, such as `success=true` with `data=null` and `error="timeout"`.

A sum type with explicit variants makes contradictory combinations **unrepresentable within the described valid data types**, provided values are genuinely constructed and checked according to those types. That reduces edge cases software must handle and makes business state easier to reason about.

## 14. Nullability, Option, and Result: Representing Absence and Failure

In many programs, an operation may **fail to find** a value. The question is: how should that be represented so callers handle it properly?

### Null and None

```python
def find_score(name: str, scores: dict[str, int]) -> int | None:
    return scores.get(name)


value = find_score("Lan", {"Lan": 0})
if value is None:
    print("No score")
else:
    print("Score:", value)  # Score: 0
```

Using `value is None` distinguishes **missing result** from a valid score of 0. Avoid writing `if not value` here, because `0` is also falsy in Python.

The type `int | None` clearly documents that the return value can be an integer or `None` in modern Python type hints. Type checkers can require handling the `None` branch before performing arithmetic.

### Nullability Must Be Part of the Contract

In languages supporting non-nullable references, a variable expected never to be null can be protected by static checks in checked regions. Yet guarantee strength varies by mode:

- **TypeScript** has `strictNullChecks`; when enabled, `null`/`undefined` usually must be handled explicitly by type.
- **Kotlin** distinguishes nullable types like `String?` from `String` in its type system.
- **Java** allows `null` for many reference types; annotations and extra analyzers help, yet the default mechanism does not eliminate all `NullPointerException`s.
- **Python** expresses nullability via `T | None` for type checkers, while runtime does not enforce annotations automatically.

Never conclude "statically typed languages cannot have null bugs".

### Result Expresses Expected Failures

An API can choose:

```text
parse_number(text) -> Result[Int, ParseError]
```

with two cases:

```text
Ok(value)
Err(error)
```

This models **expected success/failure** as typed variants. Languages like Rust use `Result<T,E>` widely; others may use unions, enums, class hierarchies, exceptions, or tuples. What matters is distinguishing **normal data errors** from **unexpected system failures**.

### Exhaustively Handling All Variants

In languages with exhaustive `match` or `switch` checks, the compiler can detect **unhandled cases** when a sum type gains a new variant.

Rust example:

```rust
fn describe(result: Result<i32, String>) -> String {
    match result {
        Ok(value) => format!("Value: {}", value),
        Err(message) => format!("Error: {}", message),
    }
}
```

The two arms cover both standard `Result` variants. If an application defines a custom enum and adds a new variant, exhaustive `match` sites can be flagged by the compiler for updating.

**Limitation:** a `Result` type guarantees callers see the declared result shapes; it does not guarantee that **error messages** or **success values** match business rules.

## 15. Mutability, Aliasing, and Lifecycle Management

Types can describe not only **value shapes**, but also restrict **how data is referenced, mutated, or owned**.

### Aliasing: Multiple Names Referencing the Same Object

```python
items = [1, 2]
alias = items
alias.append(3)

print(items)  # [1, 2, 3]
```

`items` and `alias` refer to the same list. If a function accepts `items` and mutates it, the caller observes the side effect. This affects **function contracts and shared data-structure correctness**.

Contrast with:

```python
items = [1, 2]
copy = items.copy()
copy.append(3)

print(items)  # [1, 2]
```

Here `copy` is a distinct list. Still, it is a **shallow copy**: if elements are mutable objects inside, nested references remain shared.

### A "Read-Only" Type vs. an Immutable Object

A read interface like Python's `Sequence[T]` does not expose `append`, so code depending on `Sequence` should not mutate via that method. However, the underlying object may still be a `list` mutated elsewhere, and its elements may be mutable.

Therefore, distinguish:

- **No mutation capability through the current interface**.
- **Truly immutable object**.
- **No other reference anywhere mutating the data**.

These three properties are not automatically equivalent.

### Rust: Types and Borrowing

Rust embeds **ownership, borrowing, and lifetime** rules into its type system and compile-time checks. For example:

```rust
fn sum_values(values: &[i32]) -> i32 {
    values.iter().sum()
}

fn main() {
    let numbers = vec![1, 2, 3];
    let total = sum_values(&numbers);
    println!("{}", total);  // 6
}
```

`&[i32]` is a **shared slice reference** for reading a sequence of integers, granting no write permission through that reference in normal safe code.

Rust also provides `&mut T` for mutable borrows with compiler-checked exclusivity within scope, plus synchronization primitives for shared mutation when needed. This prevents **many ownership bugs and data races in safe Rust**.

Yet one must not claim Rust's type system proves a program **never has logic errors, never deadlocks, or never overflows**. Memory and ownership guarantees address a specific class of problems; unsafe code, FFI, and runtime conditions still require analysis.

### Types and External Resources Beyond RAM

Some type systems/APIs express lifecycle states like "file opened", "uncommitted transaction", or "socket closed". Techniques like **typestate** prevent calling operations out of order, such as sending data before opening a connection.

In many mainstream languages, such rules remain enforced via **runtime checks, documentation, and tests**. The point of a stronger type system is not "more annotations", but **capturing critical invariants in rules tools can check**.

## 16. Data Crossing APIs, Files, JSON, and SQL: Boundary Type Checking

A type declared in source code does not prove external data arrives in the right shape.

### JSON Does Not Carry Every Business Type

Consider HTTP payload data:

```json
{
  "user_id": "00123",
  "quantity": 2,
  "unit_price_minor": 1500
}
```

`user_id` is stored as a string to **preserve leading zeros**, even though it looks numeric. `quantity` and `unit_price_minor` carry arithmetic meaning.

A function receiving this object must check:

- Do required fields exist?
- Are actual runtime types string, number, Boolean, null, or another structure?
- Are values in valid ranges such as `quantity > 0`?
- Are units and encodings consistent?
- Is any number outside the safe precision range of the receiving language?

### Python Boundary Validation Example

```python
from typing import TypedDict


class OrderLine(TypedDict):
    user_id: str
    quantity: int
    unit_price_minor: int


def parse_order_line(data: object) -> OrderLine:
    if not isinstance(data, dict):
        raise TypeError("Expected JSON object")

    user_id = data.get("user_id")
    quantity = data.get("quantity")
    unit_price = data.get("unit_price_minor")

    if not isinstance(user_id, str) or not user_id:
        raise ValueError("user_id must be a non-empty string")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be a positive integer")
    if type(unit_price) is not int or unit_price < 0:
        raise ValueError("unit_price_minor must be a non-negative integer")

    return {
        "user_id": user_id,
        "quantity": quantity,
        "unit_price_minor": unit_price,
    }
```

`TypedDict` **statically describes a dict with known keys**, yet does not automatically validate JSON. `parse_order_line` performs runtime validation and returns a valid result only when those conditions hold.

**Intentional limitation:** this example does not yet check all `user_id` formatting rules, integer bit widths across external systems, or maximum quantities. Those are **application-contract conditions** to add as needed.

### In TypeScript, `as T` Is Not a Validator

```typescript
type Order = { quantity: number };

const payload: unknown = JSON.parse('{"quantity": "many"}');
const unsafeOrder = payload as Order;

// Assertion does not convert "many" into a number.
console.log(typeof unsafeOrder.quantity); // "string"
```

A type assertion communicates programmer certainty to the compiler, yet **does not inspect runtime values**. You need type guards, schema validators, or real parsing when data is untrusted.

### SQL Has Its Own Type System and Limits

A column declared `INTEGER` or `DECIMAL(12,2)` defines domain and operations in the database, yet coercion rules, widths, precision/scale, and overflow behavior **vary across DBMSs**.

When an application reads values:

- Large integers can exceed JavaScript `Number`'s safe integer range.
- Decimal prices can lose precision if silently converted to binary floating-point.
- SQL `NULL` must map cleanly to a nullable/Option model.
- Timestamps require clear unit, timezone, and interpretation conventions.

Types across tiers need **explicit conversion contracts**, not the assumption that identical names like `int` or `number` mean identical semantics.

## 17. Data Types Affect Algorithms and Data Structures

Type systems do more than flag bugs. Element types determine **which operations exist, per-operation cost, and memory footprint**.

### Sorting Requires Comparison Rules

A sorting algorithm may require an interface:

```text
compare(a, b) -> negative / zero / positive
```

or a key function:

```python
records = [
    {"name": "Lan", "score": 8},
    {"name": "Minh", "score": 9},
]

sorted_records = sorted(records, key=lambda row: row["score"])
```

The type system can require `key` to return a comparable type, yet we still must define **meaningful ordering**. If `score` can be `None` or a string, clear rules are needed; an inconsistent custom comparator can cause wrong results or implementation-dependent behavior.

### Hash Tables Require Equality and Hashing Consistency

A `Map[K,V]` backed by a hash table requires consistent equality and hash functions. A critical invariant:

\[
a=b\implies hash(a)=hash(b).
\]

The converse **is not required**, since hash collisions are normal. If a mutable key changes hash-relevant contents after insertion into a Map, lookups may fail.

In Python, `dict` requires hashable keys. Plain `list` cannot be a key:

```python
cache = {}

cache[(1, 2)] = "ok"       # Tuple of ints can be a key.
# cache[[1, 2]] = "bad"   # TypeError: unhashable type: 'list'.
```

Hashability checking is part of the **data structure contract**, not merely a syntactic restriction.

### Arithmetic and Numeric Domains

An algorithm summing `n` values performs `O(n)` additions. However:

- For 32-bit integers, intermediate results may overflow.
- For arbitrary-precision integers, addition cost grows with bit length for huge numbers.
- For binary floating-point, summation order can affect rounding error.
- For decimals with rounding rules, precision and rounding points must be specified.

Hence, "`O(n)` additions" is an **operation-count model**; actual time and accuracy depend on numeric types and representations.

### Element Types and Memory Layout

An array of one million contiguous 64-bit integers uses roughly 8 MB of payload. By contrast, one million integer objects referenced through a list require **reference arrays, object headers, and allocator overhead**.

The same abstract "sequence of integers" can yield very different cache behavior and memory usage depending on **runtime and container type**. Choices such as homogeneous arrays, AoS/SoA, linked lists, and hash tables must be weighed for both **operational correctness** and **real-world performance**.

## 18. Designing Types to Prevent Business Mix-Ups

A type system earns its keep when it expresses **domain distinctions that truly matter**.

### Two Quantities Both Represented as Integers Yet Different in Meaning

`user_id` and `amount_minor` can both be integers, yet must not be treated as interchangeable in business logic. For example:

```python
def charge(user_id: int, amount_minor: int) -> None:
    ...


# Both are int, so a simple type checker
# does not catch swapped arguments:
charge(5000, 42)
```

If the caller intended `user_id=42` and `amount_minor=5000`, this call is **semantically wrong while matching the integer signature**.

### Nominal Newtypes in Python

```python
from typing import NewType

UserId = NewType("UserId", int)
MoneyMinor = NewType("MoneyMinor", int)


def charge(user_id: UserId, amount: MoneyMinor) -> None:
    print(f"Charging {amount} minor units from user {user_id}")


charge(UserId(42), MoneyMinor(5000))
```

A static type checker distinguishes `UserId` from `MoneyMinor` when annotations are checked. However, **`NewType` in Python is a type-checking helper**, not a separate runtime wrapper class: `UserId(42)` simply returns the underlying `int`. It does not validate valid ID ranges or non-negative money.

For runtime checks, use a validating factory/constructor:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    minor_units: int

    def __post_init__(self) -> None:
        if type(self.minor_units) is not int or self.minor_units < 0:
            raise ValueError("Amount must be a non-negative integer")


price = Money(1500)
```

This is a **domain type** validating invariants in its normal constructor. While `object.__new__`, reflection, or internal tampering can bypass Python class invariants, in ordinary application code this cleanly centralizes validation.

### Measurement Units Are a Type Problem

A function taking:

```python
def estimate_time(distance: float, speed: float) -> float:
    return distance / speed
```

can be called with `distance` in **meters** and `speed` in **kilometers/hour**, giving a unit-corrupted result even though both values are valid `float`s.

A clearer contract states:

```python
def estimate_seconds(distance_meters: float, speed_meters_per_second: float) -> float:
    if speed_meters_per_second <= 0:
        raise ValueError("Speed must be positive")
    return distance_meters / speed_meters_per_second
```

For stronger compile-time checks, languages/libraries can model `Meters`, `Seconds`, and `MetersPerSecond` as distinct types or use unit-of-measure systems. Descriptive naming helps readers, yet **cannot prevent unit mix-ups via type checking** if everything shares raw `float`.

### Designing Non-Contradictory States

An order model with `paid: bool`, `cancelled: bool`, `delivered: bool` can represent confusing combinations such as simultaneously delivered and cancelled under specific business rules.

An `enum` or explicit state type narrows the allowed choices. Still, if an order has multiple independent state dimensions—payment, shipping, refunds—forcing everything into one flat enum can cause **variant explosion**. Analyze entities and invariants before choosing types.

### Process for Choosing a Field's Type

1. **What does the value mean?** Identifier, count, money, timestamp, state, text?
2. **What is the valid domain?** Can it be empty, negative, huge, non-finite, or absent?
3. **Which operations make sense?** Arithmetic, comparison, lookup, iteration, unit conversion?
4. **Could it be confused with another concept sharing the same representation?** If so, consider a domain type.
5. **What are runtime and transport limits?** Overflow, precision, JSON, SQL, encoding?
6. **Who enforces invariants?** Type checker, constructor, parser, database constraint, tests, or multiple layers together?

Good type choices **prevent common mistakes from propagating across the system** while keeping interfaces clear for users.

## 19. Type Systems, Verification, and Safety: Levels of Assurance

An important concept in programming language theory is **type safety**: under a defined semantic model and type rules, properly type-checked programs never enter type-error states ruled out by that system.

In type theory, two foundational properties are often used:

- **Progress:** a well-typed closed expression is either already a value or can take a step of evaluation — under the assumptions of the formal language considered.
- **Preservation (subject reduction):** if an expression has type `T` and takes an evaluation step, the resulting expression still has a compatible type per the rules.

Conceptual notation:

\[
\Gamma\vdash e:T,\quad e\longrightarrow e'
\quad\Longrightarrow\quad
\Gamma\vdash e':T.
\]

This illustrates **preservation** in a simple type system; type systems with **subtyping**, effects, exceptions, or mutable state require more precise statements. Theorems like these are proven for **specific formal languages** and do not automatically apply verbatim to every production language.

### Type Safety Does Not Mean Every Program Is Completely Safe

A type-checked program can still:

- Loop forever without terminating.
- Exhaust RAM or hit I/O failures.
- Return the wrong business answer.
- Overflow integers per language rules.
- Use insecure cryptography.
- Contain authorization logic bugs.
- Fail in unsafe code, FFI, or unchecked external runtime data.

What a type system prevents depends strictly on **which failure states it models**.

### Static Type Checking Is Not Always Strictly "Sound"

A type checker may trade off **soundness, flexibility, and interoperability**. For example, TypeScript includes features like `any` and type assertions that bypass checks.

```typescript
let value: any = "hello";
const length: number = value; // Accepted due to any.
console.log(typeof length);   // "string" at runtime.
```

`length` is typed as `number` in TypeScript, yet the actual runtime value is a string. This does not prove "static types are useless"; it demonstrates that **escape hatches and unchecked regions** weaken guarantees.

### Gradual Typing

**Gradual typing** mixes statically typed regions with dynamically typed or unannotated regions. In environments like Python with type hints, developers can add annotations incrementally without migrating an entire codebase at once.

In return, boundaries between differently typed regions must be managed carefully: **static annotations do not guarantee runtime data validity**. Validation and contract tests remain essential at APIs, plugins, I/O, and external boundaries.

## 20. Common Misconceptions

### "Static typing means annotating every variable"

No. Many languages support **type inference** (like Java `var` or TypeScript), so types are statically checked even without writing every annotation.

### "Dynamic typing means untyped"

No. Runtime values in Python and JavaScript still have types or defined properties; operations check and react to actual runtime types.

### "With TypeScript, you don't need to validate JSON"

No. TypeScript does not validate network payloads at runtime; type assertions do not turn strings into numbers.

### "Writing `quantity: int` guarantees quantity is non-negative"

No. Standard integer types include many values outside valid domain bounds; validation or refined types are required.

### "A cast is always a safe conversion"

No. Casting can strip leading zeros, truncate decimals, round large integers, or overflow target bounds.

### "Two data kinds stored in 64 bits are semantically compatible"

No. User IDs, money, and timestamps can share byte sizes while remaining distinct concepts requiring separate rules and units.

### "Identical interfaces guarantee identical behavior"

No. A class with a matching `withdraw` signature that silently charges unannounced fees still violates behavioral contracts.

### "Generics mean every type supports every operation"

No. Generic functions need **operation constraints** or comparator/mapper functions to sort, add, or hash elements.

### "`List[Dog]` can always substitute for `List[Animal]`"

Not necessarily. If a mutable list allows adding a `Cat`, the `Dog`-only invariant breaks; variance and mutability rules apply.

### "`None` and 0 both mean no result"

No. `0` can be a valid score; use `is None` to distinguish absence in Python.

### "Python `NewType` creates a runtime-checked wrapper class"

No. `NewType` serves static type checking; runtime validation requires an explicit constructor or validator.

### "Type safety means zero bugs"

No. Types usually guarantee only a modeled class of properties; logic errors, overflow, deadlocks, security flaws, and business rules still require verification.

### "Adding more annotations makes a system secure"

No. Annotations must be **semantically accurate**, actually checked by tooling across relevant code, and paired with boundary validation. Wrong annotations or pervasive `Any`/`any` can mask issues.

### "Data types have no effect on performance"

No. Sizes, representations, object allocations, memory layout, and arithmetic costs differ substantially across fixed integers, bigints, floats, strings, and containers.

## 21. Self-Practice Exercises

Try solving each exercise before checking the answers. Clearly separate **static type**, **runtime value**, **operation rules**, and **business contract** rather than relying solely on type names.

**Exercise 1 — Values and types.** In Python, how do `42`, `"42"`, and `True` differ? What do `42 + 5` and `"42" + "5"` produce? Why shouldn't Booleans be treated as quantities even though `bool` inherits from `int` in Python?

**Exercise 2 — Static vs. dynamic typing.** An unannotated Python function accepts `a`, `b` and returns `a + b`. What happens for `(2,3)`, `("2","3")`, and `("2",3)`? At what stage does a Java `add(int,int)` function differ?

**Exercise 3 — Type inference.** Java declares `var count = 10;` and later assigns `count = "ten";`. Why is this invalid even though `int` was not written in the declaration?

**Exercise 4 — Lossy conversion.** When converting `"00042"` to integer 42, what information is lost? Give a real-world case where the string must be preserved.

**Exercise 5 — Integers and floats.** Let `x = 2**53 + 1` in Python using standard binary64 when converted to `float`. Explain why `int(float(x)) == x` can be `False`, even though the target type is still numeric.

**Exercise 6 — Type hints and runtime.** For `def f(x: int) -> int: return x + 1`, if someone calls `f("3")` in Python, do the annotations block the call? What error is expected?

**Exercise 7 — Nominal vs. structural.** Two Java classes `Point` and `Size` have identical `int x,y` fields without inheritance. Can a `Size` be assigned to a `Point` variable? Can a TypeScript function expecting `{x:number,y:number}` normally accept an object that also has `label:string` structurally?

**Exercise 8 — Generics.** Write a type-hinted Python signature for `last` taking a non-empty `list[T]` and returning the last element of type `T`. Why is `def last(items: list[object]) -> object` less precise about type relationships?

**Exercise 9 — Variance.** Assume `Dog <: Animal`. If a `list[Dog]` were passed as `list[Animal]` and the receiver appended `Cat`, what breaks? Why can `Sequence[Animal]` work better for read-only traversal?

**Exercise 10 — Nullability.** A score lookup returns `int | None`. If a student scored 0, what problem occurs with `if not result`? How should you check it?

**Exercise 11 — Product vs. sum types.** A user lookup has outcomes `found`, `not_found`, and `storage_error`. Why is a tagged union better than three independent fields `success:bool`, `user:User|null`, and `error:string|null` for ruling out contradictory states?

**Exercise 12 — Type assertions and validation.** In TypeScript, `JSON.parse` yields an object with `quantity: "many"`. The developer writes `as {quantity:number}`. Does the runtime convert `"many"` to a number? Show the right safeguard.

**Exercise 13 — Business domain.** Does `quantity: int` in Python guarantee a positive quantity? Write a runtime check accepting positive integers and rejecting `True`.

**Exercise 14 — Modeling money.** Both `user_id` and `amount_minor` are `int`. How can we reduce the risk of swapping arguments at call sites? Does `NewType` validate non-negative amounts at runtime?

**Exercise 15 — Units of measurement.** A time estimator `distance / speed` receives distance in meters and speed in km/h. Why won't a type checker seeing two `float`s catch this bug? Suggest a better contract.

**Exercise 16 — Types and data structures.** Why won't Python `dict` accept a regular `list` as a key? If a key type has `a == b` yet `hash(a) != hash(b)`, what can go wrong?

**Exercise 17 — Aliasing and immutability.** Two names reference the same Python `list`; one calls `append`. What does the other observe? Does a read-only interface prevent external code from mutating the underlying data?

**Exercise 18 — Limits of type systems.** A Java program uses valid `int`s yet overflows when adding huge numbers; a memory-safe Rust program enters an infinite loop. Are these counterexamples proving type systems useless? Explain what guarantees types provide and what they omit.

**Exercise 19 — API data validation.** An API receives JSON with `user_id="00123"`, `quantity=2`, and `unit_price_minor=1500`. Which field must remain a string? Which checks are needed before computing totals? Why is declaring a `TypedDict` alone insufficient?

**Exercise 20 — Behavioral substitutability.** Two classes both implement `withdraw(amount: int) -> int`. Class A deducts only `amount`; class B quietly deducts an extra fee. Can a function inspecting only signatures treat them as equivalent? When could B still be used legitimately?

### Answers and Hints

**Exercise 1.** `42` is `int`, `"42"` is `str`, `True` is `bool`. `42 + 5 = 47`; `"42" + "5" = "425"`. Booleans represent truth/falsity, whereas quantities have different domains and operations; do not exploit Python's `bool`-subclasses-`int` detail to mix the two meanings.

**Exercise 2.** `(2,3)` returns 5; two strings return `"23"`; string and integer raise `TypeError` when addition runs. In Java `add(int,int)`, passing `"2"` to an `int` parameter is rejected at compile time before running.

**Exercise 3.** `var` in Java performs **static type inference** from `10` as `int`. Assigning a string is incompatible even though `int` was not written explicitly in the declaration.

**Exercise 4.** Leading zeros and representation length are lost. Postal codes, account numbers, SKUs, or identifiers like `"00042"` should remain strings if those characters form part of the identity.

**Exercise 5.** Binary64 has finite precision; above \(2^{53}\), not every consecutive integer is representable. `float(x)` rounds to a nearby float, so converting back to integer cannot recover `x`.

**Exercise 6.** Annotations do not block runtime calls by default. In this example, `"3" + 1` raises `TypeError` at execution time; a static type checker can warn early if run and properly configured.

**Exercise 7.** Java does not treat two distinct nominal classes as compatible merely because they share field shapes. In TypeScript, an existing typed object with `x`, `y`, and `label` is usually accepted structurally where `x`, `y` are required; watch out for fresh object-literal rules.

**Exercise 8.**

```python
from typing import TypeVar
T = TypeVar("T")

def last(items: list[T]) -> T:
    if not items:
        raise ValueError("Empty list")
    return items[-1]
```

`list[T] -> T` preserves the relationship between element type and return type; `list[object] -> object` loses that information. With Python type checkers, `list` invariance also matters when passing `list[str]` to `list[object]`.

**Exercise 9.** The function could append `Cat` to a list expected to hold only `Dog`. Thus mutable `list[Dog]` cannot safely substitute for `list[Animal]`. `Sequence` is a read interface, permitting appropriate covariance without offering `append`.

**Exercise 10.** `0` is falsy, so `if not result` mistakes a score of 0 for "no score". Use `if result is None` to separate absence from valid zero.

**Exercise 11.** A tagged union expresses exactly one variant, each carrying only its relevant fields; states like "`success=true` yet `user=null` and `error` non-empty" cannot arise in valid data of the type when runtime respects the structure.

**Exercise 12.** No. `as` does not convert `"many"` to a number. Check types at runtime with a type guard or schema validator, reject invalid inputs, and only use the value after validation passes.

**Exercise 13.** `int` does not guarantee positivity. A clear check:

```python
if type(quantity) is not int or quantity <= 0:
    raise ValueError("quantity must be a positive integer")
```

Using `type(...) is int` also excludes `True` since `bool` subclasses `int` in Python.

**Exercise 14.** Introduce distinct domain types like `UserId` and `MoneyMinor` via `NewType` or wrapper classes, and use keyword arguments. `NewType` does not validate values at runtime; validate non-negative money separately.

**Exercise 15.** Both arguments are `float`, so standard type systems know nothing about units. Name parameters `distance_meters` and `speed_meters_per_second`, document units clearly, and convert before computing. For stronger static checks, define dedicated unit types and valid operations.

**Exercise 16.** `list` is mutable and unhashable in Python. For hash tables, equal keys must produce matching hashes; violating that invariant breaks lookups and equivalent-key grouping.

**Exercise 17.** The other name sees the appended item because both reference the same `list`. A read-only interface blocks mutation through that interface, not via other aliases to the underlying object. Stronger immutability requires ownership discipline or immutable types.

**Exercise 18.** No. Types eliminate specific classes of invalid operations; they do not prevent Java integer overflow semantics or prove termination in Rust. Arithmetic analysis, overflow checks, loop invariants, and verification tools address those properties.

**Exercise 19.** `user_id="00123"` should stay a string because leading zeros can carry identity meaning. Validate required fields, runtime types, positive integer `quantity`, non-negative integer `unit_price_minor`, amount bounds, and business units. `TypedDict` is for static checking only and performs no automatic JSON validation.

**Exercise 20.** Signatures alone do not prove behavioral equivalence. If A promises no extra fees beyond `amount`, B breaks that contract. B is only appropriate if the API explicitly documents fees and callers allow them, or under a revised contract accepted by all callers.

## 22. Practical Workflow and Type Design Checklist

When designing a new program, module, or API, follow this **reasoning flow**:

```mermaid
flowchart TD
    A["What does the data mean?"] --> B["Valid domain and units"]
    B --> C["Choose suitable types and structures"]
    C --> D["Define interfaces and contracts"]
    D --> E["Static type-check when possible"]
    E --> F["Validate data at runtime boundaries"]
    F --> G["Execute algorithms / I/O"]
    G --> H["Test behavior, errors, and performance"]
    H --> I{"Contract preserved?"}
    I -- "Not yet" --> B
    I -- "Yes" --> J["Integrate and monitor"]
```

### Detailed Checklist

1. **What does this value mean?** Quantity, identifier, money, timestamp, state, text, or optional result?
2. **Does the type describe the valid domain?** Must invalid values like negatives, NaN, empty strings, or missing keys be excluded?
3. **Have you separated value from representation?** Do bit width, object headers, floating-point, string encoding, or storage layout matter?
4. **Are any operations meaningless for this type?** E.g., adding identifiers, taking square roots of Booleans, or comparing unordered kinds.
5. **Where does type checking happen?** Pre-run type checker, runtime, or both? Are there unchecked regions or `Any`/`any`?
6. **Are conversions understood?** Could casting drop leading zeros, truncate fractions, lose precision, or overflow target bounds?
7. **Is type inference or explicit annotation needed?** Do public interfaces communicate clearly to callers and tools?
8. **Is compatibility nominal or structural?** Could two concepts sharing fields be mixed up?
9. **Are you relying on valid subtyping?** Do substitute implementations preserve **behavioral contracts**, not just signatures?
10. **Are generics sufficiently constrained?** To sort, hash, or add, have operation requirements on `T` been specified?
11. **Are containers mutable?** Could variance, aliasing, and writability make substitution unsafe?
12. **Are missing values modeled clearly?** Do `None`/`null`, Option, or Result distinguish all outcomes?
13. **Can contradictory states be represented?** Should a sum type, enum, or domain type replace scattered Boolean flags?
14. **Is there a validation boundary for untrusted data?** JSON, SQL, files, sockets, HTTP, plugins, and CLI inputs must be validated on ingress.
15. **Are units and numeric limits right?** Do `int32`, `int64`, binary64, Decimal, or BigInt match domain and acceptable error?
16. **Are domain types used to avoid meaning mix-ups?** E.g., `UserId`, `MoneyMinor`, and `DistanceMeters` should not swap silently just because all are numbers.
17. **Are resources and lifecycles managed?** Mutable references, file descriptors, sockets, transactions, and memory regions must follow their contracts.
18. **Does complexity consider element types?** Operation costs, memory, object allocation, cache, and I/O vary across representations.
19. **Are both happy and failure paths tested?** Include empty inputs, boundary values, null, conversions, large numbers, and invalid schemas.
20. **What does the type system guarantee vs. omit?** It does not replace business testing, operational error handling, authorization, or termination proofs.

### Comparison Table of Correctness Safeguards

| Tool/Mechanism | Strengths | Does not guarantee on its own |
| --- | --- | --- |
| Static declarations and type inference | Catches many type mismatches before running | Real external data validity or right business formulas |
| Runtime type checks | Catches invalid operations when concrete values arrive | That every error branch is exercised during testing |
| Generics, Protocols, interfaces | Preserves type relationships and callable operations | That all implementations preserve operation semantics |
| Nullable / Option / Result | Makes absence and failure explicit | That callers handle all branches properly |
| Domain types and validating constructors | Centralizes valid-value rules in one place | That all external data goes through the constructor |
| Ownership/borrowing | Eliminates many aliasing/lifetime errors in safe subsets | Logic correctness, deadlock freedom, arithmetic, or I/O |
| Parsers/schema validators | Checks shape and constraints of external data | That the caller has valid permissions or business eligibility |
| Tests and proofs | Verifies concrete cases or formalized properties | Unspecified requirements or uncovered inputs |

### Summary

**Data types** define what a value is, its domain, and valid operations. **Type systems** apply rules to check or guide how values are combined, enabling early bug detection, clear interface documentation, and a foundation for reasoning about programs.

Yet no generic `int` type knows whether a value is **money, a user ID, or a non-negative quantity**; nor does any annotation automatically guarantee incoming network JSON is valid. When programmers combine **data types, type rules, business contracts, boundary validation, and testing**, software becomes clearer, harder to misuse, and far more reliable. That is the deeper role of type systems in computer science: **narrowing the invalid states that can be expressed or executed, so the rest of the problem becomes clear and verifiable**.
