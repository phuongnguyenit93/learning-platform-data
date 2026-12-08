# Parametric Polymorphism, Subtyping, and Reuse by Contract

A learning platform library needs to process lists of lessons, learners, quiz results, and notifications. Should we write a separate function to get the first element for **each data type**, or can we write one generic function while preserving type information? If two classes both have a `save()` method, can a service use them interchangeably? And is having one class **inherit** from another enough to guarantee every program using the parent class still works?

Three concepts answer these questions: **parametric polymorphism**, **subtyping**, and **contract-based reuse**.

- **Parametric polymorphism** lets us write an algorithm or data structure once for many types while preserving necessary type relationships between inputs and outputs.
- **Subtype polymorphism** lets code operate against an abstract interface and accept compatible implementations of that interface.
- **Behavioral contracts** define **what must hold**, not just **what methods are named**. A substitute implementation must satisfy the expectations callers were promised.

This lesson belongs to the **Programming Languages** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. The module builds computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting knowledge to programs interacting with operating systems, networks, databases, and real-world problems. Code examples use **Python 3.10+** and `typing` static type annotations; the principles of substitution and contracts also apply across many other languages.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **parametric polymorphism**, **subtype polymorphism**, and **ad-hoc / overloading polymorphism**.
2. Write generic functions using `TypeVar`, `Generic`, and `Sequence` while preserving relationships between input element types and output types.
3. Explain the differences between `Any`, `object`, `T`, and a **union type**, avoiding unnecessary loss of type information.
4. Distinguish **inheritance**, **nominal subtyping**, and **structural subtyping**.
5. Create and use `Protocol`, abstract base classes, and minimal interfaces containing only actually needed operations.
6. Understand **covariance**, **contravariance**, and **invariance** of type parameters, and why mutable containers are normally invariant.
7. Interpret the **Liskov Substitution Principle** (LSP): do not strengthen preconditions, do not weaken postconditions, and preserve invariants and error/side-effect rules.
8. Catch "right signature, wrong behavior" designs via counterexamples, contract tests, and dependency substitution.
9. Design a generic repository and multiple adapters to reuse learning-progress logic.
10. Distinguish static type-checker guarantees from runtime verification and system-level properties such as transactions, concurrency, and performance.

## 2. Why Do Programs Need Polymorphism?

**Polymorphism** is the ability for an interface or program expression to operate across multiple type contexts or compatible implementations. Its purpose goes beyond avoiding duplicated code: polymorphism lets us express a **general rule** without tying it to irrelevant details.

Suppose we have two functions:

```python
def first_lesson(values: list[str]) -> str:
    return values[0]


def first_score(values: list[int]) -> int:
    return values[0]
```

Both functions share the exact same algorithm: retrieve the element at index 0. They differ only in **element type**. With dozens of data types, duplicating one copy per type adds no algorithmic knowledge while raising maintenance cost.

With **parametric polymorphism**, we express a single function:

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def first(values: Sequence[T]) -> T:
    if not values:
        raise ValueError("At least one element is required")
    return values[0]


lesson: str = first(["logic", "algorithm"])
score: int = first((70, 90))

assert lesson == "logic"
assert score == 70
```

Type parameter `T` carries an important meaning: **the output has the same element type contained in `values`**, not just "some arbitrary object". When passed `Sequence[str]`, type analysis tools infer the return value is `str`.

### 2.1. General, Yet Not Unconditional

This function assumes the input supports emptiness/length checks and indexing at position 0. It does **not** accept every object merely because `T` appears: `Sequence[T]` is an **interface constraint**.

Moreover, the function only satisfies its contract for **non-empty** sequences. Generality over element types **does not eliminate preconditions**.

## 3. Three Common Forms of Polymorphism

| Form | Idea | Example |
| --- | --- | --- |
| **Parametric polymorphism** | One definition uses type parameters without knowing concrete types upfront | `first(Sequence[T]) -> T` |
| **Subtype polymorphism** | Subtype objects are used where a supertype/interface is required | `notify(sender: Sender)` accepts multiple adapters |
| **Ad-hoc / overloading polymorphism** | Same operation name has distinct implementations for specific types | `+` behaves differently on numbers vs. strings |

These forms can coexist. A generic function can constrain elements to satisfy an interface, and an operator inside may have type-specific implementations.

### 3.1. Syntactic Overloading and Function Overloading Are Not Identical

In Python:

```python
assert 2 + 3 == 5
assert "a" + "b" == "ab"
```

The `+` symbol is implemented differently depending on operand types. That is an example of **ad-hoc polymorphism** semantically. In languages like Java, method names can also be **overloaded** by parameter lists. Standard Python does not dispatch between multiple same-named `def` definitions by signature the way Java does; redefining a name simply **rebinds that name to the later definition**.

### 3.2. Do Not Equate All Polymorphism with Class Inheritance

`first[T]` needs no `Animal → Dog → Cat` class hierarchy. Conversely, a service using `Protocol` can accept objects from classes that **do not inherit from any shared base class**. Reuse can stem from **type relationships**, **interfaces**, or **behavioral constraints**, not necessarily from sharing parent-class code.

## 4. Parametric Polymorphism: Type Relationships Preserved Across Functions

A generic function encapsulates logic independent of element type: extracting elements, swapping, counting, mapping, or managing containers. Type parameters state **which relationships must hold**, rather than saying "input can be anything".

### 4.1. Selecting the Last Element of a Sequence

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def last(items: Sequence[T]) -> T:
    if len(items) == 0:
        raise ValueError("Sequence must be non-empty")
    return items[-1]


assert last(["cs-01", "logic-01"]) == "logic-01"
assert last((4, 8, 12)) == 12
```

There is no `if isinstance(items[0], str)` or type-specific branching, because the algorithm **does not care** whether elements are strings, integers, or records.

### 4.2. Swapping the First Two Elements

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def swap_first_two(items: Sequence[T]) -> tuple[T, T]:
    if len(items) < 2:
        raise ValueError("At least two elements are required")
    return items[1], items[0]


assert swap_first_two([1, 2]) == (2, 1)
assert swap_first_two(["A", "B"]) == ("B", "A")
```

The output preserves the link: **both elements still share the input sequence's element type `T`**. The function does not mutate `items` and returns a new pair; generality over types does not require mutable inputs.

### 4.3. `map` Transforms Input Type `T` into Output Type `U`

```python
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")
U = TypeVar("U")


def map_values(
    items: Iterable[T],
    transform: Callable[[T], U],
) -> list[U]:
    return [transform(item) for item in items]


lengths: list[int] = map_values(
    ["logic", "data"],
    len,
)
assert lengths == [5, 4]

labels: list[str] = map_values(
    [1, 2, 3],
    lambda x: f"lesson-{x}",
)
assert labels == ["lesson-1", "lesson-2", "lesson-3"]
```

`map_values` expresses the relationship **input `T`, output `U`**. Using `object` for both would fail to express how the output type depends on `transform`'s return type.

## 5. `T`, `object`, `Any`, and Unions Have Different Meanings

Broad types are not synonyms.

| Notation | Core Meaning | Consequence |
| --- | --- | --- |
| `object` | Any Python object | Cannot assume specialized attributes exist |
| `Any` | Significant opt-out from static type checking | Flexible, yet easily hides bugs |
| `T = TypeVar("T")` | A type variable bound consistently across uses of `T` | Preserves input–output type relationships |
| `Union[int, str]` | Value belongs to one of the listed types | Requires appropriate handling per case |
| `Sequence[T]` | Indexable read sequence with elements of type `T` | Abstracts away concrete container class |

### 5.1. Returning `object` Loses Type Relationships

```python
from collections.abc import Sequence


def first_as_object(values: Sequence[object]) -> object:
    return values[0]


value: object = first_as_object(["a", "b"])
```

The caller knows `value` is an object, yet does not know **statically** that it is a string from the function's signature alone. By contrast, `first(Sequence[T]) -> T` preserves the type relationship across the call.

### 5.2. `Any` Is a Type-Check Escape Hatch, Not a Generic Parameter

```python
from typing import Any


def identity_any(value: Any) -> Any:
    return value
```

This signature does not enforce to a type checker that the return type **matches the input type**. It permits mismatched downstream operations without static warnings.

A generic function states it accurately:

```python
from typing import TypeVar

T = TypeVar("T")


def identity(value: T) -> T:
    return value


assert identity("abc") == "abc"
assert identity(123) == 123
```

### 5.3. Union Is a Set of Alternatives, Not a "Same-Type" Promise

```python
def normalize_id(value: int | str) -> str:
    return str(value)


assert normalize_id(12) == "12"
assert normalize_id("12") == "12"
```

Input accepts either an integer or a string, while output is **always a string**. This is not a `T -> T` function. Replacing the union with a `TypeVar` without reflecting what the function does would produce a misleading signature.

## 6. Generics for Data Structures: `Generic[T]`

Type parameters are not limited to functions. A container can store values of a consistent type `T` and use `T` across read and write operations.

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, value: T) -> None:
        self._items.append(value)

    def pop(self) -> T:
        if not self._items:
            raise IndexError("Empty stack")
        return self._items.pop()

    def __len__(self) -> int:
        return len(self._items)


strings: Stack[str] = Stack()
strings.push("cs-01")
strings.push("logic-01")
assert strings.pop() == "logic-01"
assert strings.pop() == "cs-01"
assert len(strings) == 0

numbers: Stack[int] = Stack()
numbers.push(1)
numbers.push(2)
assert numbers.pop() == 2
```

The `push/pop` algorithm is identical; `T` lets static type analyzers distinguish **`Stack[str]`** from **`Stack[int]`**. Static checkers warn on `strings.push(42)`, yet Python **does not enforce all type parameters automatically at runtime**.

### 6.1. Complexity Analysis

Backed by Python `list`:

- `push` is typically amortized `O(1)` at the end.
- `pop` at the end is typically `O(1)`.
- `len` is typically `O(1)`.
- Storage space is `O(n)` for n elements.

Adding `Generic[T]` or annotations **does not make an algorithm asymptotically faster**. Cost depends on data structures and implementation; type parameters primarily help **model and check interfaces**.

### 6.2. Do Not Use Generics If Types Never Vary

If a class only manages lessons with `lesson_id: str` and never swaps in other item types, a concrete class with explicit fields is clearer than an unnecessary `Generic[T]`.

A generic parameter earns its place when **its type relationship spans multiple positions** or when genuinely varied types share the same algorithm/interface.

## 7. Constraining Type Parameters: Which Operations Are Allowed?

`first` accepts arbitrary elements because it only retrieves an item. Yet a function calling `close()` or `read()` on its input must require the **corresponding capability**.

### 7.1. Bounding Types to an Interface via `Protocol`

```python
from typing import Protocol, TypeVar


class Closable(Protocol):
    def close(self) -> None:
        ...


TClosable = TypeVar("TClosable", bound=Closable)


def close_and_return(resource: TClosable) -> TClosable:
    resource.close()
    return resource


class MemoryStream:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


stream = MemoryStream()
same_stream = close_and_return(stream)

assert same_stream is stream
assert stream.closed is True
```

`TClosable` preserves the concrete input type in the return value, while `bound=Closable` guarantees **in the static type model** that the object provides a matching `close()` method. An object lacking `close()` does not satisfy the interface.

Note: `close_and_return` only illustrates method invocation. In real programs, **calling `close()` has side effects** and not every resource permits further operations afterward. The resource's contract must specify that lifecycle.

### 7.2. Constraining to a Choice of Types

A `TypeVar` can also list allowed types:

```python
from typing import TypeVar

Text = TypeVar("Text", str, bytes)


def mirror(value: Text) -> Text:
    return value + value


assert mirror("ab") == "abab"
assert mirror(b"ab") == b"abab"
```

This illustrates a constrained choice between **`str` or `bytes`** preserving the output type. However, constrained `TypeVar`s have inference limits in complex scenarios such as subclasses; when an API has distinct behavioral modes, **overloads** or separate named functions can be clearer.

## 8. Subtyping Is Substitutability in Type Contexts

If `Dog` is a subtype of `Animal` in the active type system, an expression of type `Dog` can appear wherever `Animal` is expected (provided type rules and contracts are honored).

```python
class Animal:
    def speak(self) -> str:
        return "..."


class Dog(Animal):
    def speak(self) -> str:
        return "woof"


class Cat(Animal):
    def speak(self) -> str:
        return "meow"


def animal_sound(animal: Animal) -> str:
    return animal.speak()


assert animal_sound(Dog()) == "woof"
assert animal_sound(Cat()) == "meow"
```

`animal_sound` depends only on `Animal`'s **`speak() -> str` interface**. It needs no `if type(animal) is Dog` dispatch; object method dispatch handles it.

### 8.1. "Subtype" and "Subclass" Are Not Absolute Synonyms

- **Class inheritance** is a language mechanism for code reuse and class hierarchies.
- **Subtyping** is a relation accepted by the type system allowing an object to substitute for another type.
- **Behavioral substitutability** is a stricter requirement: the substitute must satisfy every expectation callers are entitled to rely upon.

A subclass can inherit method names while implementing them in ways that **violate the contract**. Conversely, two unrelated classes with no shared parent can still satisfy the same **structural interface**.

### 8.2. Do Not Assume Every Language Handles Subtyping Identically

Some languages emphasize **nominal subtyping** (explicit `extends`/`implements`), while others support **structural subtyping** (based on interface shape). Rules for inheritance, visibility, generics, and variance also differ. This lesson uses Python `Protocol` to illustrate structural subtyping, not as a claim that it is the only model.

## 9. Nominal and Structural Subtyping

### 9.1. Nominal Subtyping

A class counts as implementing an interface because it **declares its relationship** with the parent class/interface, per language rules.

In Python, inheriting from a base class creates a nominal relationship:

```python
class NotificationSender:
    def send(self, recipient: str, message: str) -> None:
        raise NotImplementedError


class ConsoleSender(NotificationSender):
    def send(self, recipient: str, message: str) -> None:
        print(f"To {recipient}: {message}")
```

`ConsoleSender` explicitly subclasses `NotificationSender`. Yet raising `NotImplementedError` at runtime in the parent is a **manual convention**, not a strict abstract enforcement mechanism.

### 9.2. Structural Subtyping with `Protocol`

```python
from typing import Protocol


class Sender(Protocol):
    def send(self, recipient: str, message: str) -> None:
        ...


class RecordingSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


def notify(
    sender: Sender,
    recipient: str,
    message: str,
) -> None:
    sender.send(recipient, message)


fake = RecordingSender()
notify(fake, "sv-01", "You completed the lesson")

assert fake.sent == [
    ("sv-01", "You completed the lesson")
]
```

`RecordingSender` **does not need to inherit from `Sender`** to satisfy `Protocol` in structural type checking, so long as its method signature matches.

### 9.3. Runtime Duck Typing Differs from Static Structural Typing

Python normally follows "if the object provides the needed behavior, use it". At runtime, `notify` calls `sender.send(...)`; if the object lacks that method, a runtime error is raised.

`Protocol` adds **documentation and static checkability**, without automatically verifying deep parameter constraints or runtime postconditions. **Duck typing** is a coding style relying on available runtime behavior; **structural typing** models type compatibility via interface shape.

### 9.4. `@runtime_checkable` Is Not Contract Testing

```python
from typing import Protocol, runtime_checkable


@runtime_checkable
class HasClose(Protocol):
    def close(self) -> None:
        ...


class SocketLike:
    def close(self) -> None:
        pass


assert isinstance(SocketLike(), HasClose)
```

Runtime checking on this kind of protocol mainly checks **member presence**; it does not check full parameter types, return types, or `close()` semantics. Never use `isinstance(obj, HasClose)` to conclude an object **closes resources properly, is thread-safe, or never fails**.

## 10. Abstract Classes, Protocols, and Interface Design

Python supports abstract classes via `abc.ABC` and `@abstractmethod`:

```python
from abc import ABC, abstractmethod


class Storage(ABC):
    @abstractmethod
    def read(self, key: str) -> bytes:
        raise NotImplementedError


class InMemoryStorage(Storage):
    def __init__(self) -> None:
        self._data: dict[str, bytes] = {}

    def read(self, key: str) -> bytes:
        return self._data[key]

    def put(self, key: str, value: bytes) -> None:
        self._data[key] = value


storage: Storage = InMemoryStorage()
assert isinstance(storage, Storage)
```

`ABC` requires subclasses to implement abstract methods **before instantiation**, whereas `Protocol` suits independent classes that simply match a shape. Yet neither **proves business contracts** from signatures alone.

### 10.1. Choosing the Right Tool for the Need

| Need | Suitable Option | Notes |
| --- | --- | --- |
| Only need read behavior | Small `Protocol` with `read` | Do not drag in write/delete APIs unnecessarily |
| Subclasses share base logic in a controlled family | `ABC` and inheritance | Can introduce coupling to parent implementation |
| Generic function preserving element type | `TypeVar` and `Sequence[T]` | No class hierarchy needed |
| Need multiple interchangeable implementations | `Protocol`/`ABC` + contract tests | Matching signatures alone are insufficient |
| Single simple implementation, rarely changing | Concrete function or class | Avoid pointless abstraction layers |

### 10.2. Narrow Interfaces Reduce Assumptions

If a function only needs `read(key)`, do not demand a bloated interface containing `delete`, `commit`, `rollback`, and `replicate`. Narrow interfaces:

- Make writing test fakes much faster.
- Make building adapters over diverse systems easier.
- Reduce the surface area every implementation must support.
- Avoid classes "faking compliance" by raising `NotImplementedError` for unimplemented methods.

Reusability **increases** when contracts fit actual needs tightly, not when interfaces bloat to include every conceivable operation.

## 11. Motivation for Covariance, Contravariance, and Invariance

Suppose `Dog` is a subtype of `Animal`. Question: can `Container[Dog]` be treated as `Container[Animal]`?

The answer depends on **how `Container` uses its type parameter `T`**.

- **Covariant:** if `Dog <: Animal`, then `Container[Dog] <: Container[Animal]`.
- **Contravariant:** direction reverses; a handler accepting broader input works where a handler for narrower input is needed.
- **Invariant:** `Container[Dog]` and `Container[Animal]` cannot substitute for each other merely because `Dog <: Animal`.

### 11.1. Why Are Mutable Lists Usually Invariant in Element Type?

```python
class Animal:
    pass


class Dog(Animal):
    def bark(self) -> str:
        return "woof"


class Cat(Animal):
    pass


def add_cat(animals: list[Animal]) -> None:
    animals.append(Cat())


dogs: list[Dog] = [Dog()]

# A sound static type checker rejects this:
# add_cat(dogs)
#
# If allowed, dogs would contain a Cat while declared
# as a list containing only Dog.
```

If `list[Dog]` were automatically treated as `list[Animal]`, `add_cat` could insert a `Cat` into a list promised to hold only `Dog`. That breaks type safety and could crash code calling `dog.bark()` on a `Cat`.

Thus Python's `list[T]` is treated by static checkers as **invariant** in `T`. Python runtime still permits operations if type checking is ignored: **annotations are not runtime safety fences**.

### 11.2. Why Can Read-Only Interfaces Be Covariant?

```python
from collections.abc import Sequence


class Animal:
    def speak(self) -> str:
        return "..."


class Dog(Animal):
    def speak(self) -> str:
        return "woof"


def chorus(animals: Sequence[Animal]) -> list[str]:
    return [animal.speak() for animal in animals]


dogs: list[Dog] = [Dog(), Dog()]
assert chorus(dogs) == ["woof", "woof"]
```

`Sequence[Animal]` exposes only **reading** elements as `Animal`, offering no method to append a `Cat` into the caller's list. Therefore `Sequence` is modeled as **covariant** in its element type: `Sequence[Dog]` substitutes for `Sequence[Animal]`.

This describes the **granted interface** to the function, not a claim that the underlying real-world object is deeply immutable or unshared.

### 11.3. Variance Rules Table

| Concept | Subtyping direction assuming `Dog <: Animal` | Intuition |
| --- | --- | --- |
| Covariant | `ReadOnly[Dog] <: ReadOnly[Animal]` | Places reading `Animal` can accept `Dog` |
| Contravariant | `Consumer[Animal] <: Consumer[Dog]` | A processor of any `Animal` handles `Dog` safely |
| Invariant | `MutableBox[Dog]` cannot replace `MutableBox[Animal]` | Reading and writing in both directions breaks type safety |

The symbol `<:` here denotes **conceptual subtyping**, not a Python operator.

## 12. Function Parameters and Return Types: Variance Directions

Function types have two roles:

- **Input** is what the function must **accept**.
- **Output** is what the function promises to **provide**.

A function handling **any `Animal`** can surely handle a `Dog`. Hence, where a processor of `Dog` is needed, we can supply the broader function accepting `Animal`.

Conversely, a site expecting a handler for **any `Animal`** cannot accept a function that only handles `Dog`, because the caller might pass a `Cat`.

### 12.1. `Callable` Example

```python
from collections.abc import Callable


class Animal:
    pass


class Dog(Animal):
    pass


def describe_any_animal(animal: Animal) -> str:
    return "Animal"


def describe_dog(dog: Dog) -> str:
    return "Dog"


def show_dog(
    dog: Dog,
    describe: Callable[[Dog], str],
) -> str:
    return describe(dog)


assert show_dog(Dog(), describe_any_animal) == "Animal"
assert show_dog(Dog(), describe_dog) == "Dog"
```

Parameter `describe` in `show_dog` is invoked **only with `Dog`**. Both a function taking `Animal` and one taking `Dog` work safely.

### 12.2. General Rule for Function Types

Consider two function types `A -> R` and `B -> S`. When `A` is broader than `B` and `S` is narrower than `R` appropriately, a function taking `A` and returning `S` can substitute where one taking `B` and returning `R` is expected:

**Parameter types are contravariant; return types are covariant.**

For instance, if a display module expects:

```text
Dog -> Animal
```

we can supply:

```text
Animal -> Dog
```

because the substitute **accepts more inputs** and **returns a more specific output**. This is the standard function-type rule; languages may still have exceptions for methods, callbacks, or historical compatibility.

### 12.3. Output Type Example

```python
from collections.abc import Callable


def make_dog() -> Dog:
    return Dog()


def take_factory(factory: Callable[[], Animal]) -> Animal:
    return factory()


animal: Animal = take_factory(make_dog)
assert isinstance(animal, Dog)
```

The caller only requires `Animal`; a factory returning `Dog` makes a **stronger guarantee** about its output and fits cleanly.

## 13. Declaring Variance in Generic Interfaces

In Python 3.10, `TypeVar` accepts `covariant=True` or `contravariant=True` for user-defined generic interfaces.

### 13.1. Covariant Read Interface

```python
from typing import Generic, TypeVar

T_co = TypeVar("T_co", covariant=True)


class ReadBox(Generic[T_co]):
    def __init__(self, item: T_co) -> None:
        self._item = item

    def get(self) -> T_co:
        return self._item
```

A `ReadBox[Dog]` can be used where `ReadBox[Animal]` is expected, because callers can only **read an `Animal`**, with no public method to put a `Cat` into the dog box.

```python
box_of_dogs: ReadBox[Dog] = ReadBox(Dog())
box_of_animals: ReadBox[Animal] = box_of_dogs

assert isinstance(box_of_animals.get(), Animal)
```

This snippet assumes `Animal` and `Dog` are defined as in section 12. **Covariance is a static interface guarantee**; sneaking around the public API to mutate `_item` breaks that design assumption.

### 13.2. Contravariant Write Interface

```python
from typing import Generic, TypeVar

T_contra = TypeVar("T_contra", contravariant=True)


class Consumer(Generic[T_contra]):
    def consume(self, item: T_contra) -> None:
        print(type(item).__name__)


any_animal_consumer: Consumer[Animal] = Consumer()
dog_consumer: Consumer[Dog] = any_animal_consumer
dog_consumer.consume(Dog())
```

Since `Consumer[Animal]` handles every `Animal`, it satisfies `Consumer[Dog]`. Assignment goes in the **contravariant** direction, opposite `ReadBox`.

### 13.3. Read-Write Containers Are Usually Invariant

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class MutableBox(Generic[T]):
    def __init__(self, item: T) -> None:
        self.item = item

    def get(self) -> T:
        return self.item

    def set(self, item: T) -> None:
        self.item = item
```

A `MutableBox[Dog]` both **returns `Dog`** and **allows replacing its contents with `Dog`**. Treating it as `MutableBox[Animal]` would allow `set(Cat())`; going the reverse way breaks `get()` returning `Dog`. Hence safe design keeps it **invariant**.

### 13.4. Distinguish Type Invariance from Program Invariants

The word *invariant* appears in two distinct contexts:

1. **Type invariance:** the type of `Container[T]` does not vary with subtyping on `T`.
2. **Program invariant:** a property that must remain true across valid program states.

These are different concepts. `MutableBox[T]` is invariant in its **type parameter**, yet its stored value is **mutable**. Conversely, a tuple is immutable at its outer layer while having specific variance rules for element types.

## 14. Liskov Substitution Principle (LSP)

The **Liskov Substitution Principle (LSP)** states: if `S` is truly a proper subtype of `T`, code relying only on **`T`'s contract** must still behave correctly when any `T` object is replaced with an `S` object.

This is a requirement on **observable behavior**, not just syntax or method lists. A subclass having all parent methods yet violating the parent's specification is **not a safe substitute** for callers relying on the contract.

### 14.1. From the Caller's Perspective

Suppose a function requires `Repository` with contract:

```text
get(key):
    - Return the matching record if it exists.
    - Raise NotFound if it does not exist.
    - Do not mutate records merely by reading.

save(key, value):
    - On success, subsequent reads within the promised consistency
      scope will observe the written value.
    - On failure, raise an error per contract; never fake success.
```

An in-memory adapter, SQLite adapter, and remote API adapter may share the **exact same method signatures**. Yet if one adapter silently ignores `save` while returning success, it **violates the postcondition**, breaking business logic.

### 14.2. Four Key Contract Dimensions

| Contract aspect | Requirement on substitute implementation |
| --- | --- |
| **Preconditions** | Cannot require **stronger** conditions than the original contract |
| **Postconditions** | Cannot guarantee **less** than the original contract |
| **Invariants** | Cannot break properties callers are entitled to rely upon |
| **Observable errors/side effects** | Cannot introduce failure modes or effects contrary to promises |

The rule "do not strengthen preconditions, do not weaken postconditions" is a standard test for **behavioral subtyping**. Real systems also have contracts covering timing, resources, ordering, concurrency, or durability whenever **specified** and relied upon by callers.

## 15. Counterexample: Mutable Square and Mutable Rectangle

Geometrically, every square is a rectangle, yet a **mutable `Square` object** is not necessarily a valid behavioral subtype of a **mutable `Rectangle`** with independent width and height setters.

### 15.1. `Rectangle`'s Contract

```python
class Rectangle:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height

    def set_width(self, width: int) -> None:
        self.width = width

    def set_height(self, height: int) -> None:
        self.height = height

    def area(self) -> int:
        return self.width * self.height


def resize_then_area(rect: Rectangle) -> int:
    rect.set_width(5)
    rect.set_height(4)
    assert rect.width == 5
    assert rect.height == 4
    return rect.area()


assert resize_then_area(Rectangle(1, 1)) == 20
```

The caller relies on the contract: **setting `width` preserves `height`**, and **setting `height` preserves `width`**.

### 15.2. `Square` Preserves Equal Sides by Breaking the Parent Contract

```python
class Square(Rectangle):
    def __init__(self, side: int) -> None:
        super().__init__(side, side)

    def set_width(self, width: int) -> None:
        self.width = width
        self.height = width

    def set_height(self, height: int) -> None:
        self.width = height
        self.height = height


square = Square(2)
square.set_width(5)
square.set_height(4)
assert (square.width, square.height) == (4, 4)
```

`resize_then_area(square)` fails `assert rect.width == 5` expected for `Rectangle`; the caller's postcondition is broken. **Syntactic inheritance holds, yet behavioral substitution fails.**

### 15.3. A Better Model

Define an interface for **shapes with area** instead of forcing `Square` to inherit a `Rectangle` with independent dimension setters:

```python
from dataclasses import dataclass
from typing import Protocol


class Shape(Protocol):
    def area(self) -> int:
        ...


@dataclass(frozen=True)
class ImmutableRectangle:
    width: int
    height: int

    def area(self) -> int:
        return self.width * self.height


@dataclass(frozen=True)
class ImmutableSquare:
    side: int

    def area(self) -> int:
        return self.side * self.side


def total_area(shapes: list[Shape]) -> int:
    return sum(shape.area() for shape in shapes)


assert total_area([
    ImmutableRectangle(5, 4),
    ImmutableSquare(3),
]) == 29
```

These two classes **do not need to subclass one another**. They share the **`area() -> int`** contract, satisfying `total_area` without confusion over independent width/height mutation.

**Note:** this simple example uses integers without validating non-negative dimensions. If `Shape`'s contract requires non-negative area, implementing classes must **validate dimensions** to preserve that guarantee.

## 16. Preconditions and Postconditions in Practice

A frequent violation is a subtype **tightening preconditions**.

### 16.1. Rejecting Inputs That Were Valid on the Parent

Suppose a `Writer` interface promises to accept **any string**, including the empty string:

```python
from typing import Protocol


class Writer(Protocol):
    def write(self, text: str) -> None:
        """Accept any string; empty string is a valid no-op."""
        ...
```

An implementation:

```python
class RejectEmptyWriter:
    def write(self, text: str) -> None:
        if not text:
            raise ValueError("Empty strings not accepted")
```

has a matching signature yet **violates `Writer`'s precondition**: callers were promised `write("")` works, while this implementation rejects it. Static type checkers cannot detect that contradiction from method names and type hints.

One fix is **revising the base contract** if business rules forbid empty strings, or fixing the implementation to allow empty strings per contract. Never silently alter input rules when adding a new adapter.

### 16.2. Weakening Postconditions

Suppose `save(value)` promises that after success, `get()` returns the written value. A `NoOpRepository` whose `save` simply runs `pass` and reports success is a **broken substitute**, despite having the right methods.

If a system provides **asynchronous writes** where results appear only after confirmation, the contract must state **timing** and **consistency level** accurately. Adapters are compared against the published contract, not private assumptions.

### 16.3. Errors and Side Effects Are Also Behavior

A `read` adapter that unexpectedly **deletes data after reading**, or a `get` that turns every DB outage into `None` ("not found"), can break caller logic.

Conversely, an implementation adding **extra optional capabilities** usually does not violate LSP so long as **promised operations** keep their semantics. Distinguish adding features on a separate interface from changing behavior of the base interface.

## 17. Distinguishing Static Subtyping from Dynamic Contract Compliance

Static type checkers answer: does a value **have a compatible interface shape and type relationship?** They rarely prove:

- `sort` actually returns a **sorted** sequence.
- `save` durably persists data before returning success.
- `withdraw` never leaves balance negative outside policy.
- `send` avoids duplicate notifications on retry.
- `read` enforces authorization boundaries.

### 17.1. Two Verification Layers

| Layer | Typical tools | Capabilities |
| --- | --- | --- |
| **Type/interface compatibility** | Type checker, `Protocol`, `ABC` | Catches missing methods and parameter/return type mismatches |
| **Behavioral compatibility** | Specifications, invariants, contract tests, proofs, integration tests | Verifies actual outputs, errors, state transitions, and side effects |

Both layers **complement each other**. Code can pass type checking yet break business logic; or run on test inputs yet go **unchecked statically** due to missing annotations or `Any`.

### 17.2. Runnable Code Does Not Mean Type Promises Hold

```python
from typing import Any


def risky_first(data: Any) -> Any:
    return data[0]
```

For a non-empty list, this works. For an integer, a dict without key `0`, or an empty list, it fails. Using `Any` adds flexibility yet **does not make arbitrary inputs valid**.

Never replace an entire interface with `Any` just to silence a type checker. Define the exact interface, real data types, or runtime checks before using values.

## 18. Contract Tests Across Multiple Implementations

When an interface has multiple adapters, run the **same contract test suite** against every adapter to check shared expectations.

### 18.1. Simple Set Interface Example

```python
from typing import Protocol


class StringSet(Protocol):
    def add(self, value: str) -> None:
        ...

    def contains(self, value: str) -> bool:
        ...


def check_string_set_contract(store: StringSet) -> None:
    store.add("cs-01")
    assert store.contains("cs-01")
    store.add("cs-01")  # Adding a duplicate does not lose the element.
    assert store.contains("cs-01")
    store.add("logic-01")
    assert store.contains("logic-01")
    assert store.contains("cs-01")
```

An implementation backed by a Python set:

```python
class PythonStringSet:
    def __init__(self) -> None:
        self._items: set[str] = set()

    def add(self, value: str) -> None:
        self._items.add(value)

    def contains(self, value: str) -> bool:
        return value in self._items


check_string_set_contract(PythonStringSet())
```

Another adapter might use a database, provided it **satisfies the same contract**. Against a real DB, the suite must isolate test data, clean up afterward, handle transactions, and test infrastructure errors; an in-memory unit test cannot prove database behavior.

### 18.2. Contract Tests Must Be Thorough Enough

If tests only check `contains("A")` is `True` right after `add("A")`, a stub hard-coding `return True` would pass. Include:

- Initial empty or known state.
- Multiple distinct values.
- Repeated operations and edge cases.
- Expected behavior on absent items.
- Side effects and stability across operation sequences.
- Failure, timeout, and conflict cases if part of the contract.

Testing cannot exhaust infinite states. For critical contracts, pair tests with **invariant analysis**, property-based tests, and integration tests.

## 19. Separating Read and Write Capabilities: Impact on Subtyping and Design

Repositories typically offer both `get` and `put`. Yet functions that only **read data** should not demand write access.

### 19.1. Covariant `Reader`, Contravariant `Writer`

```python
from typing import Protocol, TypeVar

T_co = TypeVar("T_co", covariant=True)
T_contra = TypeVar("T_contra", contravariant=True)


class Reader(Protocol[T_co]):
    def read(self) -> T_co:
        ...


class Writer(Protocol[T_contra]):
    def write(self, value: T_contra) -> None:
        ...
```

- `Reader[Dog]` can serve code needing `Reader[Animal]` if `Dog <: Animal`.
- `Writer[Animal]` can serve code needing `Writer[Dog]`.

When one interface both reads and writes `T`, safety usually requires **invariance**, just like `MutableBox[T]`.

### 19.2. Least Privilege and Testability

A reporting function:

```python
from collections.abc import Iterable
from typing import Protocol, TypeVar

T_co = TypeVar("T_co", covariant=True)


class Supplier(Protocol[T_co]):
    def get(self) -> T_co:
        ...


def count_records(source: Supplier[Iterable[object]]) -> int:
    return sum(1 for _ in source.get())
```

only needs to **obtain an iterable and count**. It should not receive an adapter capable of deleting records needlessly. Minimal interfaces also simplify testing by requiring only tiny fakes.

**Note:** an `Iterable` might be single-pass or infinite; `count_records` does not terminate on infinite iterables. Type compatibility **does not guarantee termination**.

## 20. Code Reuse Differs from Behavioral Reuse

Inheritance is sometimes used to **share implementation code**. Yet **behavioral reuse** requires interfaces and contracts clear enough for callers to remain independent of concrete implementations.

### 20.1. Inheriting to Share an Algorithm

```python
class BaseExporter:
    def export(self, values: list[str]) -> str:
        return "\n".join(values)


class CsvExporter(BaseExporter):
    pass
```

This reuses `export` via inheritance, yet `CsvExporter` lacks comma/quote escaping required for CSV, making its class name **misleading about its contract**. Inheriting code alone does not produce a compliant CSV exporter.

### 20.2. Composition and Parameterized Behavior

Instead of forcing every exporter to subclass a shared implementation, organize it as:

```python
from collections.abc import Callable, Iterable


def export_lines(
    values: Iterable[str],
    *,
    encode: Callable[[str], str],
) -> str:
    return "\n".join(encode(v) for v in values)


assert export_lines(
    [" a ", " b "],
    encode=str.strip,
) == "a\nb"
```

The function accepts a **per-record encoding behavior** parameter; real formats still specify exact encoding rules. This reuses the **traversal and joining flow** while injecting encoding policy externally.

### 20.3. Choosing Between Inheritance and Composition

| Inheritance | Composition / Passing behavior |
| --- | --- |
| Fits clear subtyping relationships and parent contracts | Fits sharing a focused capability |
| Can share code or internal hooks | Easy to swap components at runtime |
| Can lock in rigid parent–child hierarchies | Usually reduces coupling to parent internals |
| Requires careful LSP verification | Still requires verifying the passed component's contract |

**Composition does not automatically make code right**; it avoids unnecessary inheritance coupling. If an injected callback misbehaves, outputs still fail.

## 21. Connection to Dependency Injection

**Dependency injection** supplies a component's dependencies from outside, typically via function parameters or constructors. **Subtype polymorphism** and **`Protocol`** let the component accept varied dependency implementations behind a unified interface.

```mermaid
flowchart TD
    Entry["Composition root"] --> Service["CompletionService"]
    Service --> Port["Repository[Progress] — contract"]
    Memory["MemoryRepository[Progress]"] -. implements .-> Port
    Database["DatabaseRepository[Progress]"] -. implements .-> Port
    Test["Contract tests"] --> Memory
    Test --> Database
```

The objective is not "more classes", but ensuring:

1. Business logic calls only **needed operations**.
2. Each adapter **satisfies the same contract** for outputs and errors.
3. Startup wiring selects the **real adapter** or **fake** per environment.
4. Tests verify against the **shared interface**, not accidental quirks of one implementation.

### 21.1. Why Do We Need Both Generics and Subtyping?

A repository may store:

- `Progress` for learner status.
- `Lesson` for the lesson catalog.
- `Attempt` for submission attempts.

**Generic `Repository[T]`** preserves record type `T`. **Subtyping via `Protocol`** lets multiple adapters store the same `T`. These two dimensions are **orthogonal and complementary**.

For example:

```text
Repository[Progress]
   ^ can be satisfied by:
   +-- MemoryRepository[Progress]
   +-- SQLiteProgressRepository
   +-- FakeProgressRepository

Repository[Lesson]
   ^ can also use:
   +-- MemoryRepository[Lesson]
   +-- Lesson-specific adapter
```

Not every backend supports all record types identically. If schemas or storage constraints differ, a generic repository **does not magically enable storing every `T`**; contracts and adapters must document limits clearly.

## 22. Case Study: Generic Repository and Lesson Completion Logic

We design a repository for **reading and writing records of type `T`**. The goal is preserving type relationships and allowing adapter substitution when **behavior matches the contract**.

### 22.1. Repository Specification

Our illustrative interface has two methods:

```text
read(key: str) -> T
    - If key exists, return the stored object value.
    - If key does not exist, raise KeyError.
    - Reading must not delete or modify the record.

write(key: str, value: T) -> None
    - Upon returning normally, a subsequent read(key) within the same
      consistency scope returns the written value.
    - Overwrites the value associated with key.
    - On failure, raise an error rather than reporting false success.
```

**Scope limits of this example contract:** does not yet promise crash durability, concurrent update safety, version checks, or multi-record transactions. Those require expanded contracts and corresponding adapters.

### 22.2. Generic Interface, Domain Record, and In-Memory Adapter

```python
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Generic, Protocol, TypeVar


T = TypeVar("T")


class Repository(Protocol[T]):
    def read(self, key: str) -> T:
        """KeyError if key does not exist."""
        ...

    def write(self, key: str, value: T) -> None:
        """Overwrite; immediate subsequent read must observe new value."""
        ...


class MemoryRepository(Generic[T]):
    def __init__(self, initial: dict[str, T] | None = None) -> None:
        self._items: dict[str, T] = dict(initial or {})

    def read(self, key: str) -> T:
        return self._items[key]

    def write(self, key: str, value: T) -> None:
        self._items[key] = value


@dataclass(frozen=True)
class Progress:
    learner_id: str
    completed: frozenset[str]
```

`MemoryRepository[T]` is generic; it stores `Progress`, `Lesson`, or other record types chosen by the caller. Because `Repository[T]` is a **`Protocol`**, `MemoryRepository` does not have to inherit from `Repository` to be compatible.

**Repository invariance:** `read` and `write` both use **`T`**. Since `T` appears in both output and input positions, this interface is **invariant** in `T`. Never assume `Repository[Dog]` can act as `Repository[Animal]` when writes are allowed.

### 22.3. Business Function Depending Only on the Contract

```python
def complete_lesson(
    repository: Repository[Progress],
    learner_id: str,
    lesson_id: str,
    *,
    catalog: frozenset[str],
) -> Progress:
    if not learner_id:
        raise ValueError("learner_id cannot be empty")
    if not lesson_id or lesson_id not in catalog:
        raise ValueError("lesson_id not in catalog")

    current = repository.read(learner_id)
    if current.learner_id != learner_id:
        raise ValueError("Repository returned mismatched learner")
    if not current.completed <= catalog:
        raise ValueError("Invalid progress data")

    if lesson_id in current.completed:
        return current

    updated = replace(
        current,
        completed=current.completed | {lesson_id},
    )
    repository.write(learner_id, updated)
    return updated
```

This function:

1. Validates request arguments.
2. Reads progress through the interface.
3. Leaves state untouched if the lesson is already completed.
4. Builds a new `Progress` value with the expanded completion set.
5. Persists via `Repository[Progress]` and returns the updated value.

It does not care whether records live in a dict, SQLite, or HTTP service. **Yet for safe adapter swapping, every adapter must uphold the same read–write contract** for values, errors, and consistency.

### 22.4. Running with the In-Memory Repository

```python
catalog = frozenset({"cs-01", "logic-01", "db-01"})
before = Progress(
    learner_id="sv-01",
    completed=frozenset({"cs-01"}),
)

memory: MemoryRepository[Progress] = MemoryRepository({
    "sv-01": before,
})

after = complete_lesson(
    memory,
    "sv-01",
    "logic-01",
    catalog=catalog,
)

assert before.completed == frozenset({"cs-01"})
assert after.completed == frozenset({"cs-01", "logic-01"})
assert memory.read("sv-01") == after

again = complete_lesson(
    memory,
    "sv-01",
    "logic-01",
    catalog=catalog,
)
assert again is after
```

This snippet assumes definitions from 22.2 and 22.3 are in scope. Using `frozenset` inside `Progress` protects prior snapshots from **in-place mutation via `completed`**.

### 22.5. Fake Adapter to Observe Side Effects

To verify **no write occurs if the lesson is already completed**, use a counting fake:

```python
class CountingRepository(MemoryRepository[Progress]):
    def __init__(self, initial: dict[str, Progress]) -> None:
        super().__init__(initial)
        self.writes = 0

    def write(self, key: str, value: Progress) -> None:
        self.writes += 1
        super().write(key, value)


fake = CountingRepository({
    "sv-01": Progress("sv-01", frozenset({"cs-01"}))
})

complete_lesson(
    fake, "sv-01", "logic-01", catalog=catalog
)
assert fake.writes == 1

complete_lesson(
    fake, "sv-01", "logic-01", catalog=catalog
)
assert fake.writes == 1  # No write when nothing changed.
```

This fake supports **unit testing** of business contracts. It does not prove a real adapter is safe under concurrent access; that requires dedicated design and testing.

## 23. Running the Same Contract Tests Against Multiple Repositories

To swap adapters safely, maintain **contract tests** executable against any implementation of the interface. The suite below checks basic repository postconditions.

```python
from collections.abc import Callable


def check_repository_contract(
    make_repo: Callable[[], Repository[str]]
) -> None:
    repo = make_repo()

    try:
        repo.read("missing")
    except KeyError:
        pass
    else:
        raise AssertionError("read on missing key must raise KeyError")

    repo.write("a", "first")
    assert repo.read("a") == "first"

    repo.write("b", "second")
    assert repo.read("a") == "first"
    assert repo.read("b") == "second"

    repo.write("a", "updated")
    assert repo.read("a") == "updated"
    assert repo.read("b") == "second"


check_repository_contract(lambda: MemoryRepository[str]())
```

### 23.1. Why Not Just Check Method Existence?

An adapter can have both `read` and `write` yet:

- `write` drops data silently.
- `read` returns a value for the wrong key.
- `write("b", ...)` accidentally deletes key `"a"`.
- `read` returns `None` instead of `KeyError` for missing keys.

All of those **match the signatures** yet **violate the contract**. Testing operation sequences reveals actual behavior.

### 23.2. What These Tests Still Do Not Verify

These cases do not test:

- Data durability across restarts.
- Race conditions across threads or processes.
- Write atomicity.
- Network faults, storage quotas, or permissions.
- Serialization support for arbitrary `T`.

Whenever a contract expands, expand tests for those properties. Never call adapters "fully interchangeable" after testing only a few happy-path calls.

## 24. Upgrading the Contract to Prevent Lost Updates

A plain read–write repository is vulnerable to **lost updates** when two processes read stale state concurrently:

```text
Initially:
  {cs-01}, version=4

Request A reads version 4, proposes adding logic-01.
Request B reads version 4, proposes adding db-01.

A writes its proposal.
B writes its proposal based on the old version.

Result:
  B can overwrite A, losing logic-01.
```

A stronger contract requires **version-conditioned writes**. That is not merely renaming a method; it **adds a consistency guarantee**.

### 24.1. Interface for Versioned Updates

```python
from typing import Protocol, TypeVar

T = TypeVar("T")


class VersionedRepository(Protocol[T]):
    def read(self, key: str) -> tuple[T, int]:
        """Return data and current version."""
        ...

    def compare_and_write(
        self,
        key: str,
        value: T,
        *,
        expected_version: int,
    ) -> int:
        """Atomically write if version matches; return new version.

        Must raise VersionConflict on mismatch.
        """
        ...
```

A SQL adapter can enforce `WHERE version = :expected_version` inside an **atomic `UPDATE` statement** and verify the affected row count. On conflict, the application must **re-read the newer version and recompute the transition**. Unconditional overwriting violates the upgraded contract.

### 24.2. Never Force an Old Adapter to "Comply" via a No-Op

If a legacy adapter lacks atomic compare-and-swap, adding `compare_and_write` that **ignores `expected_version`** does not make it a compliant `VersionedRepository`. That is classic **"fake interface compliance"**.

Legitimate choices include:

- Replacing the adapter or adding real synchronization.
- Defining a narrower interface promising only sequential read/write.
- Changing architecture so a **single writer actor** serializes state updates within scope.

### 24.3. Environmental Dependencies Cannot Be Solved by Types Alone

In production systems, a repository depends on:

- DB transactions, isolation levels, schemas, and indexes.
- Retries after timeouts.
- Duplicate-event deduplication rules.
- Connections dropping before receiving an ACK.
- Replication consistency policies.

Generics and `Protocol` **expose the needed boundaries and contracts**, yet cannot implement those guarantees by themselves. Transaction algorithms, integration tests, and operational monitoring are still required.

## 25. Generics Across Languages: Shared Concepts, Different Runtimes

Languages implement parametric polymorphism differently:

| Language / Mechanism | How the concept is expressed | Notes |
| --- | --- | --- |
| **Python `typing.TypeVar`, `Generic`** | Generic types for static checkers/IDEs | Annotations do not enforce element types at runtime |
| **Java generics** | `List<String>`, bounded type parameters | Normally uses **type erasure** at runtime |
| **C++ templates** | `template<typename T>` | Typically generates/compiles code per used type; distinct model from Java |
| **TypeScript generics** | `function identity<T>(x:T):T` | Checked statically, then erased in emitted JavaScript |
| **Rust generics/traits** | `fn f<T: Trait>(...)` | Trait-bounded, typically monomorphized for static generics |

This is an orientation overview. Specific languages also offer trait objects, dynamic dispatch, specialization, reified generics in some ecosystems, or compiler optimizations.

### 25.1. Java Example (Not Runnable in Python)

```java
static <T> T first(List<T> items) {
    if (items.isEmpty()) {
        throw new IllegalArgumentException("empty");
    }
    return items.get(0);
}
```

`<T>` introduces the type parameter, while `List<T>` and return type `T` preserve the element-type relationship.

### 25.2. TypeScript Example

```typescript
function first<T>(values: readonly T[]): T {
  if (values.length === 0) {
    throw new Error("empty");
  }
  return values[0];
}

const name: string = first(["logic", "algorithm"]);
```

`readonly T[]` forbids mutating the array **through this interface**, without guaranteeing another reference cannot mutate the same array at JS runtime. This mirrors distinguishing a **read-only view** from **deep immutability**.

### 25.3. Execution Models Differ

Do not assume from the word `generic` that every language emits separate code per type or knows exact element types at runtime. Specifically:

- Java erases most type-argument metadata at runtime.
- C++ templates are instantiated and compiled for concrete types used.
- Python typing supports static analysis and limited introspection, without checking elements of `list[str]` on `append`.

Performance optimization must be grounded in the **specific language, data structures, and compiler/runtime**.

## 26. Python Generics Are Not Runtime Data Validators

In Python:

```python
from typing import TypeVar

T = TypeVar("T")


def identity(value: T) -> T:
    return value


assert identity(5) == 5
assert identity("hello") == "hello"
```

`TypeVar` expresses type relationships for static tools, while `identity` simply returns the passed object at runtime.

### 26.1. List Type Hints Do Not Check Every Element

```python
def sum_scores(scores: list[int]) -> int:
    return sum(scores)


assert sum_scores([2, 3, 5]) == 10
```

If code bypasses the type checker and passes `["a","b"]` to `sum_scores`, the `list[int]` hint **does not** stop the call. The failure surfaces inside `sum`. At JSON, DB, or API boundaries, you must **parse and validate structure/domains** per contract.

### 26.2. `isinstance` with Generics Has Limits

```python
values = ["a", "b"]
assert isinstance(values, list)

try:
    isinstance(values, list[str])
except TypeError:
    pass
else:
    raise AssertionError("Parameterized generics do not support this runtime check")
```

`isinstance(values, list[str])` is not a standard runtime check to confirm **all elements are `str`**. In Python 3.10, checking against a parameterized generic alias raises `TypeError`. To validate a list of lesson IDs, check **the container, every element, and business rules**.

### 26.3. Runtime Validation Is a Separate Responsibility

```python
def parse_lesson_ids(value: object) -> list[str]:
    if not isinstance(value, list):
        raise ValueError("Expected a list")
    if not all(isinstance(x, str) and x for x in value):
        raise ValueError("Every lesson ID must be a non-empty string")
    return value.copy()


assert parse_lesson_ids(["cs-01", "logic-01"]) == [
    "cs-01", "logic-01"
]
```

Returning `value.copy()` isolates the caller's outer list from the input list. Because elements here are **immutable strings**, a shallow copy suffices to prevent container mutations from leaking. Nested mutable structures require deeper isolation.

## 27. Common Misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| Generics mean "accept anything without checking" | Generics preserve relationships and constraints | Use `TypeVar`, `Protocol`/`Sequence` appropriately |
| `Any` and `TypeVar` are equivalent | `Any` drops checks; `T` links positions | Use `T` when type relationships matter |
| Inheritance guarantees substitutability | Subclasses can break pre/postconditions | Verify behavioral subtyping / LSP |
| Having matching method names means the contract holds | Signatures do not verify outputs or errors | Write contract tests and check invariants |
| Every generic container is covariant | Mutable containers allow writes that break safety | Separate reading, writing, and variance |
| `list[Dog]` can always substitute for `list[Animal]` | A `Cat` could be appended into the `Dog` list | Use `Sequence` for read-only views |
| A callback taking `Dog` handles any `Animal` | `Cat` might not be supported by the callback | Function inputs are contravariant |
| Returning a narrower subtype is dangerous | Subtypes can offer stronger guarantees | Function outputs are covariant when contract holds |
| `@runtime_checkable` verifies full signatures | Checks member presence primarily | Pair type checkers with behavioral tests |
| `ABC` guarantees business correctness | Only enforces method implementation | Requires explicit behavioral specs |
| If a fake repository passes, the real DB works too | Concurrency, transactions, and network errors differ | Run integration tests and check consistency |
| DI automatically makes adapters equivalent | Injected dependencies can still misbehave | Rely on contracts and validation |
| Larger interfaces are more reusable | Implementations must stub unneeded methods | Prefer narrow interfaces |
| Generics make code faster automatically | Speed depends on algorithms and runtimes | Analyze complexity separately |
| Type hints validate API payloads automatically | Python does not enforce all hints at runtime | Parse and validate at boundaries |
| Identical `save` names mean identical durability | Consistency and durability guarantees differ | Specify timing and durability explicitly |

## 28. Practice Exercises with Answers

### Exercise 1 — Parametric Polymorphism

**Prompt:** Write a function returning the last element of a sequence of element type `T`, preserving the result's type relationship.

**Answer:**

```python
from collections.abc import Sequence
from typing import TypeVar

T = TypeVar("T")


def last_item(items: Sequence[T]) -> T:
    if not items:
        raise ValueError("Empty sequence")
    return items[-1]


assert last_item(["A", "B"]) == "B"
assert last_item((1, 2, 3)) == 3
```

Taking `Sequence[T]` and returning `T` preserves element type across calls.

### Exercise 2 — `object` vs. `T`

**Prompt:** Why is `def first(items: Sequence[object]) -> object` less expressive than `def first(items: Sequence[T]) -> T`?

**Answer:** Using `object` only promises the output is some object, losing the exact link between `items`'s element type and the return type. `T` ensures the return shares the caller's element type, allowing accurate static inference.

### Exercise 3 — Covariance and Mutable Lists

**Prompt:** Given `Dog <: Animal`, why can't `list[Dog]` be assigned automatically to `list[Animal]`?

**Answer:** Through `list[Animal]`, code could append a `Cat`. The original `list[Dog]` would then contain a `Cat`, breaking type safety. `list` is invariant in `T` in Python typing.

### Exercise 4 — Read-Only Interface

**Prompt:** A function iterates over `Dog`/`Animal` items and calls `speak()`, without adding items. Should it accept `list[Animal]` or `Sequence[Animal]` to allow `list[Dog]`?

**Answer:** `Sequence[Animal]` is better because it declares a read interface, covariant in element type. Callers can pass `list[Dog]` while the function cannot append a `Cat`.

### Exercise 5 — Contravariance of Callbacks

**Prompt:** `process_dog` requires `Callable[[Dog], str]`. Can a callback accepting `Animal` and returning `str` be passed?

**Answer:** Yes. A callback handling **any `Animal`** can certainly handle a `Dog`. Function input parameters are **contravariant**.

### Exercise 6 — Covariance of Return Types

**Prompt:** A function expects `Callable[[], Animal]`. Can a factory returning `Dog` be passed?

**Answer:** Yes, if `Dog` is a subtype of `Animal`. The caller expects an `Animal`, and a `Dog` fulfills a stronger guarantee. Function outputs are **covariant**.

### Exercise 7 — Inheritance Violating LSP

**Prompt:** `Square` subclasses `Rectangle` and updates height inside `set_width`. If `Rectangle`'s contract says `set_width` changes only width, what breaks?

**Answer:** `Square` breaks `set_width`'s **postcondition** under `Rectangle`'s contract, since height is not preserved. Model both via an interface like `Shape.area()` if callers only need area.

### Exercise 8 — Strengthening Preconditions

**Prompt:** `parse(text: str)` promises to accept all strings including empty strings and return a special valid result. A new adapter raises an error on empty strings. Is it a safe substitute?

**Answer:** No. The new adapter demands a **stronger precondition** than the base interface; valid callers under the original contract can fail.

### Exercise 9 — Weakening Postconditions

**Prompt:** `Repository.write` promises written values are immediately visible to `read`. A new adapter queues writes asynchronously and returns `None` immediately without waiting for persistence. Can it swap in directly?

**Answer:** No if immediate read-your-writes visibility is promised. The new adapter's guarantee is weaker. Either revise the **interface/contract** into an async queued write with separate confirmation, or wait for persistence before returning.

### Exercise 10 — Structural `Protocol`

**Prompt:** `RecordingSender` defines `send(recipient: str, message: str) -> None` without inheriting from `Sender(Protocol)`. Can it satisfy the interface?

**Answer:** Yes, under `Protocol`'s **structural typing** if signatures match. Even so, verifying whether `send` behaves per contract still requires behavioral tests.

### Exercise 11 — `ABC` vs. `Protocol`

**Prompt:** When should `ABC` be chosen over `Protocol`?

**Answer:** `ABC` fits when you want an explicit class family sharing implementation or enforcing abstract methods on instantiation. `Protocol` fits when independent classes merely need to supply matching capabilities, especially at adapter boundaries.

### Exercise 12 — Narrow API Design

**Prompt:** A function only looks up a lesson title by ID; why shouldn't it take an interface exposing read, write, delete, backup, migration, and transaction controls?

**Answer:** Overly broad interfaces inflate coupling and hinder creating fakes/adapters; the function also receives far more power than needed. A **read-only** interface like `get_lesson(id)` matches its responsibility.

### Exercise 13 — Generic Repository

**Prompt:** Explain the role of `T` in `Repository[T]` with `read(key) -> T` and `write(key,value: T)`.

**Answer:** `T` binds **both read and written records to the same type**. Choosing `Repository[Progress]` informs callers `read` returns `Progress` and `write` expects `Progress`, preventing accidental `Lesson` writes when type-checked.

### Exercise 14 — Contract Testing

**Prompt:** A fake always returns `True` from `contains`. It passes a test that only runs `add("A")` then checks `contains("A")`. What more must be tested?

**Answer:** Initial empty state must return `False`, multiple distinct keys, duplicate adds, deletions if supported, and interleaved operation sequences. Tests should expose **hard-coded** stubs instead of real storage.

### Exercise 15 — Python Type-Check Limits

**Prompt:** Why can't `isinstance(values, list[str])` validate an entire list of strings in Python 3.10?

**Answer:** Parameterized `list[str]` is not supported as an `isinstance` target and raises `TypeError`. Check `isinstance(values, list)` and then validate each element and domain rule.

### Exercise 16 — Dependency Injection

**Prompt:** A lesson completion service takes `Repository[Progress]`. What are the benefits of injecting the repository via parameter/constructor rather than opening DB connections inside every method?

**Answer:** Dependencies become explicit in signatures, fakes/adapters swap easily, lifecycles are configured at startup, and core logic decouples from infrastructure. Still, adapters must satisfy **behavioral contracts**, not just method signatures.

### Exercise 17 — Concurrency

**Prompt:** A and B both read `version=4` and write distinct completion sets. Is `Repository[T]` with plain `read/write` enough to prevent lost updates?

**Answer:** No. You need an **atomic compare-and-write** contract, transaction control, or effective synchronization, plus conflict handling that re-reads and retries.

### Exercise 18 — Reuse via Contract

**Prompt:** `MemoryRepository` and `DatabaseRepository` both provide `read/write`. Under what conditions can they swap safely?

**Answer:** They need **compatible type signatures** and must match **semantics** for missing keys, overwrites, read visibility, errors, and all published guarantees. Run **the same contract test suite** plus DB-specific integration tests.

## 29. Checklist for Designing Reusable Interfaces

1. **Reuse goal:** do you need one algorithm over many types, or multiple implementations behind one interface?
2. **Type relationships:** does `T` appear in inputs, outputs, or both? Is a `TypeVar` actually needed?
3. **Minimal constraints:** does the algorithm only need `Iterable`, `Sequence`, `Callable`, `Protocol`, or a concrete class?
4. **Preserve type info:** are you using `Any`/`object` unnecessarily instead of `T`?
5. **Read vs. write:** can the container mutate elements? What should its variance be?
6. **Subtyping:** is a language subclass truly behaviorally substitutable?
7. **Interface size:** does it declare unneeded methods or guarantees it cannot uphold?
8. **Preconditions:** could a new adapter reject inputs valid under the old contract?
9. **Postconditions:** could a new adapter report success without fulfilling its promise?
10. **Invariants:** do operations preserve data and state invariants?
11. **Errors:** does it distinguish not-found, bad input, network failures, and version conflicts?
12. **Side effects:** could a "read" operation mutate state unexpectedly?
13. **Contract tests:** does one shared suite test all adapters, including edge cases?
14. **Runtime validation:** is untrusted JSON/DB data validated beyond type hints?
15. **Concurrency:** does the repository state atomicity, isolation, and retry rules explicitly?
16. **Lifecycle:** are network/DB connections created and closed at proper boundaries?
17. **Performance:** could swapping adapters significantly alter query counts, copies, or allocations?
18. **Simplicity:** would a small generic function or `Protocol` work better than an inheritance hierarchy?

### Glossary Table

| Term | Brief Meaning |
| --- | --- |
| **Parametric polymorphism** | Same algorithm/structure parameterized across different type arguments |
| **TypeVar** | Preserves type relationships across multiple positions in a signature |
| **Generic[T]** | Class or interface parameterized by type `T` |
| **Subtype polymorphism** | Using a subtype where a compatible supertype/interface is expected |
| **Nominal typing** | Compatibility declared explicitly via name/inheritance/`implements` |
| **Structural typing** | Compatibility determined by interface member structure |
| **Protocol** | Structural interface declaration for Python typing |
| **ABC** | Abstract base class with abstract methods |
| **Covariance** | Preserves subtyping direction as type arguments vary |
| **Contravariance** | Reverses subtyping direction for type arguments |
| **Invariance** | Disallows substitution in either direction from element subtyping alone |
| **LSP** | Substitutes must uphold the behavioral contract of the expected type |
| **Precondition** | Condition callers must satisfy before invoking an operation |
| **Postcondition** | Guarantee ensured upon successful completion of an operation |
| **Program invariant** | Property preserved across all valid states |
| **Contract test** | Test suite verifying multiple implementations against the same behavior |
| **Dependency injection** | Supplying dependencies externally through interfaces |
| **Adapter** | Implementing an interface using a specific technology or storage |

## 30. Conclusion

**Parametric polymorphism** solves writing one algorithm or structure for multiple types while preserving crucial input–output type links. **Subtype polymorphism** lets code depend on an interface and swap implementations. They are not two names for the same idea: generics answer **"which types can this general algorithm work over?"**, whereas subtyping answers **"which objects satisfy the required interface?"**

**Safe** reuse goes beyond class names, inheritance, or a `Protocol` passing a type checker. Callers also rely on **preconditions, postconditions, invariants, error rules, and side effects**. The Liskov Substitution Principle reminds us that an adapter or subclass is truly substitutable only when it keeps those promises; **matching signatures never guarantee matching behavior**.

In real software, `Repository[T]` shares one interface across record types, and `Protocol` lets an in-memory store swap with a DB adapter or test fake. Yet generics and DI alone never guarantee **transactions, concurrency safety, durability, authorization, or performance**. By choosing narrow interfaces, accurate variance, clear contracts, and shared contract tests, you can build extensible, verifiable, and reliable components across algorithms, programming languages, operating systems, networks, and databases.
