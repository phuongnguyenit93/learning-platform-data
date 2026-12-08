# Functions, Parameters, Arguments, and Return Values

In a learning platform, multiple screens and services need to check how many lessons a learner has completed, calculate progress percentages, or evaluate certificate eligibility. If each place rewrites the formula independently, a single place forgetting empty lists or double-counting lessons makes results inconsistent. **Functions** package a processing step into a named unit with explicit inputs and outputs that other parts can reuse.

For example, instead of scattering a completion-percentage formula across the application, we can define `tinh_phan_tram(da_hoan_thanh, tong_so_bai)` and call it wherever needed. To do this properly, we must distinguish **parameters** in a function definition, **arguments** at a call site, **return values**, and possible **side effects**.

This lesson belongs to the **Programming Foundations** chapter of the computer science fundamentals platform. Concepts connect to abstraction, conditional logic, algorithms, data structures, execution cost, testing, and boundaries with operating systems, networks, and databases.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **function definition**, **function call**, **formal parameters**, **actual arguments**, **local variables**, and **return values**.
2. Read and write Python functions using positional arguments, keyword arguments, default parameters, `*args`, and `**kwargs` under a clear contract.
3. Explain the difference between `return`, `print`, `raise`, and **not returning a value explicitly**.
4. Understand Python's name-to-object binding mechanism, distinguishing **rebinding a parameter** from **mutating a mutable object**.
5. Apply preconditions, postconditions, input checks, types, and boundary cases to build verifiable functions.
6. Separate pure computation from I/O and side effects to improve reuse, testing, and maintainability.
7. Use recursive functions, functions as values, and higher-order functions when appropriate while evaluating time/memory cost.

## 1. What Is a Function and Why Do We Need Functions?

A **function in programming** is a processing unit that can be invoked by name or reference. A function can accept input data through parameters, execute a procedure, and **return a value** to the caller; in many languages and models, functions can also produce **side effects** such as mutating state or writing files.

Distinguish four components:

| Component | Question to answer | Example |
| --- | --- | --- |
| **Function name** | What task is being requested? | `tinh_tong` |
| **Parameters** | In the definition, what inputs does the function require? | `a`, `b` |
| **Body** | What are the processing steps and conditions? | `tong = a + b` |
| **Return value** | What result does the call produce for the caller? | `return tong` |

First example:

```python
def tinh_tong(a: int, b: int) -> int:
    tong = a + b
    return tong


ket_qua = tinh_tong(4, 7)
print(ket_qua)  # 11
```

Here:

- `def tinh_tong(a: int, b: int) -> int:` **defines** the function.
- `a` and `b` are **parameters**; `4` and `7` are **arguments** at the call.
- `tong` is a variable created during that function execution.
- `return tong` passes the value `11` back to the calling expression.
- `print(ket_qua)` is a **display action**, outside the computation function.

### 1.1. Data-Flow Diagram of a Call

```mermaid
flowchart LR
    A["Call site: tinh_tong(4, 7)"] --> B["Bind arguments: a=4, b=7"]
    B --> C["Execute body: tong=a+b"]
    C --> D["return 11"]
    D --> E["Call site: ket_qua=11"]
```

A call does not have to produce output by printing to the screen. The value `11` can be assigned to a variable, passed to another function, placed into an object, or returned in an API response.

### 1.2. Benefits of Structuring a Program into Functions

A function with a **clear responsibility and contract** enables:

- **Abstraction:** callers need to know **what** the function does without reading every inner step.
- **Reuse:** multiple places apply the same rule without duplicating code.
- **Testing:** specific inputs can be supplied and checked against expected outputs.
- **Fault isolation:** knowing whether a bug belongs to data fetching, computation, or display.
- **Changing implementations:** optimizing internals while keeping the externally observable contract intact.

However, splitting into many tiny functions is not automatically better. A function with a vague name, too many parameters, or hidden global state dependencies can make a program harder to understand.

## 2. Parameters and Arguments: Same Data, Two Different Moments

**Formal parameters** are the names declared in a **function definition**. **Arguments** (actual arguments) are the values or expressions supplied at a **function call**.

```python
def loi_chao(ten: str, loi_mo_dau: str) -> str:
    return f"{loi_mo_dau}, {ten}!"


thong_diep = loi_chao("Lan", "Xin chào")
print(thong_diep)  # Xin chào, Lan!
```

`ten` and `loi_mo_dau` are parameters; `"Lan"` and `"Xin chào"` are arguments. When the function is called, arguments are evaluated and bound to the corresponding parameter names.

### 2.1. Positional Arguments

With positional arguments, **passing order** determines which parameter gets which value:

```python
def hieu(a: int, b: int) -> int:
    return a - b


print(hieu(10, 3))  # 7
print(hieu(3, 10))  # -7
```

The two calls are not equivalent because subtraction **is not commutative**. For functions with multiple parameters of the same type, swapping positions is an easy-to-miss bug.

### 2.2. Keyword Arguments

Python lets you specify explicitly which parameter receives which value:

```python
print(hieu(a=10, b=3))  # 7
print(hieu(b=3, a=10))  # 7
```

In both calls above, the order in which names are written does not change argument binding because each name is explicit. This helps with functions having easily confused parameters like `start`, `end`, and `limit`.

### 2.3. A Parameter Cannot Be Passed Twice

```python
def nhan(a: int, b: int) -> int:
    return a * b


print(nhan(2, b=4))  # 8

# Wrong: parameter a receives two arguments.
# nhan(2, a=3, b=4)
# TypeError

# Wrong: missing required parameter b.
# nhan(2)
# TypeError
```

**The count, binding style, and accepted types of arguments** are part of the function's interface. When designing an internal API, avoid renaming parameters that may be passed by keyword without checking impacts on callers.

## 3. Return Values: `return` Is Not `print`

**`return`** terminates **the current function call** and hands a value back to the caller. **`print`** only creates a side effect writing text to standard output in typical environments; it does not turn printed text into the function's result.

```python
def tong_in_ra(a: int, b: int) -> None:
    print(a + b)


def tong_tra_ve(a: int, b: int) -> int:
    return a + b


x = tong_in_ra(2, 3)    # Prints 5 to the screen.
y = tong_tra_ve(2, 3)  # Prints nothing; y receives 5.

print(x)  # None
print(y)  # 5
```

If an application needs to compute tuition and place the result into JSON or save it to a database, the calculation function should **return data**. Printing belongs at the command-line UI layer or intentional diagnostic output.

### 3.1. `return` Immediately Ends the Call

```python
def phan_loai_diem(diem: int) -> str:
    if diem >= 50:
        return "Pass"
    return "Fail"


print(phan_loai_diem(49))  # Fail
print(phan_loai_diem(50))  # Pass
```

When `return "Pass"` runs, the subsequent `return "Fail"` **does not execute in that call**.

A function may have multiple `return` points. However, every valid execution path must be checked to ensure **it returns the right kind of result**. Multiple `return`s do not by themselves cause bugs; bugs happen when a path misses handling or breaks the contract.

### 3.2. What Happens Without an Explicit `return`?

In Python:

```python
def khong_tra_ve():
    x = 5


def return_rong():
    return


print(khong_tra_ve())  # None
print(return_rong())   # None
```

The default result of a function finishing normally without `return expression` is `None`. This **does not mean** the number `0`, empty string `""`, or Boolean `False`.

### 3.3. Returning Multiple Values Using a Tuple

A Python function can write:

```python
def chia_lay_thuong_du(a: int, b: int) -> tuple[int, int]:
    if b == 0:
        raise ValueError("Divisor must be non-zero")
    return divmod(a, b)


thuong, du = chia_lay_thuong_du(17, 5)
print(thuong)  # 3
print(du)      # 2
```

`return divmod(a,b)` returns a **two-element tuple**. The assignment `thuong, du = ...` unpacks the tuple into two variables. Do not infer that this is two independent return channels in the sense that every language works like Python.

### 3.4. Return Values and Exceptions Are Two Different Control Paths

A function can **return a valid result**, **report an error via an exception**, or fail at runtime. If `raise` lets an exception propagate unhandled out of the function, the call **does not complete via the normal `return` path**.

```python
def chia(a: float, b: float) -> float:
    if b == 0:
        raise ZeroDivisionError("Cannot divide by 0")
    return a / b


print(chia(10, 2))  # 5.0
# chia(10, 0) will raise ZeroDivisionError.
```

Choosing between **returning a status value** and **raising an exception** must follow the contract. For example, "student not found" may be a normal situation represented by `None`; "corrupted data file" may be an error that must be raised explicitly. Do not collapse all errors into `None` if `None` is also a valid outcome.

## 4. Function Signatures and Input/Output Contracts

A **function signature** in Python describes the name and parameters, including argument passing style, defaults, and type annotations when present. A **function contract** is broader than the signature: it specifies the valid input domain, output meaning, edge cases, exceptions, and side effects.

A contract can be written as:

```text
Function: tinh_ty_le_hoan_thanh

Inputs:
  - da_xong: completed lessons, integer >= 0
  - tong_bai: total lessons, integer >= 0
  - da_xong <= tong_bai

Outputs:
  - float in [0.0, 1.0] if tong_bai > 0
  - 0.0 when tong_bai = 0 by product convention

Errors:
  - ValueError/TypeError when inputs violate contract

Side effects:
  - Does not mutate arguments; no network, disk, or DB calls
```

For completed lessons `d` and positive total lessons `t`:

$$
\operatorname{ty\_le}(d,t)=\frac{d}{t}.
$$

When `t=0`, mathematics leaves `0/0` undefined. Returning `0.0` is an **illustrative business convention**, not the result of division. Another system might return `None` meaning "not enough data to compute," but must define it explicitly.

### 4.1. Implementation with Contract Validation

```python
def tinh_ty_le_hoan_thanh(da_xong: int, tong_bai: int) -> float:
    if type(da_xong) is not int or type(tong_bai) is not int:
        raise TypeError("Both arguments must be integers")
    if da_xong < 0 or tong_bai < 0:
        raise ValueError("Lesson counts cannot be negative")
    if da_xong > tong_bai:
        raise ValueError("Completed lessons cannot exceed total")
    if tong_bai == 0:
        return 0.0
    return da_xong / tong_bai


print(tinh_ty_le_hoan_thanh(3, 4))  # 0.75
print(tinh_ty_le_hoan_thanh(0, 0))  # 0.0 by convention
print(tinh_ty_le_hoan_thanh(4, 4))  # 1.0
```

This function rejects `True` even though in Python `bool` is a subclass of `int`. Checking `type(x) is int` is a decision **serving a contract that requires true integers**, not the only check usable for every API.

### 4.2. Preconditions, Postconditions, and Invariants

- **Precondition**: what must hold when the function starts, e.g., `0 ≤ da_xong ≤ tong_bai`.
- **Postcondition**: what must hold when the function completes normally, e.g., `0.0 ≤ result ≤ 1.0` under the convention above.
- **Invariant**: a property preserved during execution, especially useful for loops.

We can write a simple Hoare specification:

$$
\{0\le d\le t,\ t>0\}\quad
r\gets d/t
\quad\{0\le r\le 1\}.
$$

This example does not replace testing or proofs for full floating-point implementation details, yet clarifies the rationale behind input conditions and output bounds.

### 4.3. Type Annotations Do Not Enforce Types at Runtime

`def f(x: int) -> int` provides information for readers and static type checkers; **Python does not automatically reject wrong-typed arguments just because annotations exist**. To protect API boundaries receiving JSON, HTTP, or untrusted data, **runtime validation** or an appropriate validation mechanism is still needed.

## 5. Default Arguments: Convenient, but Understand When Values Are Created

A **default parameter** supplies a value used when the caller omits the corresponding argument:

```python
def xep_loai(diem: int, nguong_dat: int = 50) -> str:
    if not 0 <= diem <= 100:
        raise ValueError("Score must be in [0, 100]")
    if not 0 <= nguong_dat <= 100:
        raise ValueError("Threshold must be in [0, 100]")
    return "Pass" if diem >= nguong_dat else "Fail"


print(xep_loai(55))             # Pass (default threshold 50)
print(xep_loai(55, 60))         # Fail
print(xep_loai(55, nguong_dat=50))  # Pass
```

Default parameters save callers from repeating common values. However, defaults are **part of the interface**: changing `nguong_dat=50` to 60 alters behavior for every call that omits the threshold.

### 5.1. Pitfall: Mutable Default Values

In Python, default-value expressions are evaluated **when the function is defined**, not recreated on each call. Thus, using a list as a default value can retain state from prior calls:

```python
# WRONG example if each call is expected to get an independent list:
def them_sai(x, items=[]):
    items.append(x)
    return items


print(them_sai(1))  # [1]
print(them_sai(2))  # [1, 2] - still the same default list.
```

Correct version when a new list is needed if none is passed:

```python
def them_dung(x: int, items: list[int] | None = None) -> list[int]:
    if items is None:
        items = []
    items.append(x)
    return items


print(them_dung(1))  # [1]
print(them_dung(2))  # [2]
```

In the right version, `None` acts as a **marker that no list was provided**. If the contract allows passing `None` with its own meaning, use a distinct sentinel to distinguish **omitted argument** from **explicitly passed None**.

### 5.2. Safe Defaults Do Not Mean All Values Are Immutable

Immutable values like `0`, `False`, `None`, or ordinary strings do not create `items=[]`-style shared-state bugs. Still, **a default value can be an object** pointing to a shared structure; examine object mutability and body behavior, not just the type name.

## 6. Argument Passing in Python: Binding Names to Objects

A common confusion is "Python always passes by value" or "Python always passes by reference like C++ pointers." A more verifiable description is: **arguments are objects bound to parameter names for the function call** (*call by sharing / object reference passing*).

The function receives a reference to **the same object** held by the caller. **Rebinding the parameter name** does not replace the caller's variable; however, **mutating a mutable object** can be observed by the caller.

### 6.1. Rebinding a Parameter Does Not Rebind the Caller's Variable

```python
def tang_so(x: int) -> None:
    x = x + 1


n = 10
tang_so(n)
print(n)  # 10
```

Inside the function body, `x = x + 1` binds `x` to a new integer. The outer variable `n` remains bound to the original integer object. This does not mean the call ignored the argument; it means **name assignment inside a function is local**.

### 6.2. Mutating a Shared List Is Observable at the Call Site

```python
def them_hoc_vien(ds: list[int], hoc_vien_id: int) -> None:
    ds.append(hoc_vien_id)


ids = [101]
them_hoc_vien(ids, 102)
print(ids)  # [101, 102]
```

`ds` and `ids` both point to the same list; `append` **mutates that list itself**. This is a **side effect observable through the argument**, even though the function returns nothing.

### 6.3. Rebinding a List Parameter Does Not Modify the Outer List

```python
def thay_list(ds: list[int]) -> None:
    ds = [999]  # Name ds points to a new list in function scope.


ids = [101, 102]
thay_list(ids)
print(ids)  # [101, 102]
```

Comparison:

| Operation inside function | Behavior |
| --- | --- |
| `ds.append(x)` | Mutates the list referenced by both caller and function |
| `ds[0] = x` | Mutates an element inside the original list if valid |
| `ds = [x]` | Rebinds parameter name `ds` to another list; leaves caller variable unchanged |
| `return ds + [x]` | Creates a new list and returns it; caller decides whether to reassign |

### 6.4. Designing Non-Mutating Functions When Appropriate

```python
def them_id_khong_mutate(
    ids: list[int], hoc_vien_id: int
) -> list[int]:
    return ids + [hoc_vien_id]


cu = [101]
moi = them_id_khong_mutate(cu, 102)
print(cu)   # [101]
print(moi)  # [101, 102]
```

In exchange, creating a new list costs **`O(n)` time and memory** to copy `n` element references under Python's list model, whereas `append` typically has amortized `O(1)` cost. This is a **trade-off** between avoiding side effects and resource usage; no single choice fits every problem.

## 7. Variable Scope: Local, Enclosing, and Global

**Scope** specifies where a name is looked up when the program runs. A function should maintain a clear boundary between **received inputs** and **temporary values** inside its body.

### 7.1. Local Variables

```python
def tinh_diem_cong(diem_goc: int) -> int:
    diem_thuong = 5
    ket_qua = diem_goc + diem_thuong
    return ket_qua


print(tinh_diem_cong(40))  # 45
# print(diem_thuong)       # NameError outside the function.
```

`diem_thuong` belongs to the function's scope and does not become a variable in the caller. Keeping temporary data local reduces hidden dependencies and the risk of overwriting names elsewhere.

### 7.2. Python's LEGB Name-Resolution Rule

For many name lookups, Python searches in order:

1. **Local:** the current local scope.
2. **Enclosing:** scopes of enclosing functions, from nearest to farthest.
3. **Global:** the module scope.
4. **Builtins:** built-in names such as `len`, `sum`.

Example:

```python
nguong_toan_cuc = 50


def tao_bo_kiem_tra(nguong: int):
    def dat(diem: int) -> bool:
        return diem >= nguong
    return dat


kiem_tra_60 = tao_bo_kiem_tra(60)
print(kiem_tra_60(55))  # False
print(kiem_tra_60(65))  # True
```

The function `dat` uses `nguong` from the enclosing scope. This is a **closure**: the returned function retains access to needed bindings from the environment where it was created.

### 7.3. `global` and `nonlocal` Should Not Be Default Shortcuts

If a function must **rebind a name** in module scope, it can use `global`; if it must rebind a name in the nearest appropriate enclosing function, it can use `nonlocal`.

```python
def tao_bo_dem():
    count = 0

    def tang() -> int:
        nonlocal count
        count += 1
        return count

    return tang


next_value = tao_bo_dem()
print(next_value())  # 1
print(next_value())  # 2
```

This example uses `nonlocal` to retain state across calls. In practice, if state is complex or requires concurrency, an object/class or more explicit state-management mechanism may be preferable.

**Prefer passing data via parameters and returning results** instead of having functions read/write many undeclared global variables. Global state makes testing, parallel execution, and reuse harder.

## 8. Pure Functions, Side Effects, and Determinism

A **pure function** has outputs depending solely on its arguments and **causes no observable side effects**. With the same inputs and arithmetic semantics, it always returns the same result.

```python
def tinh_tong_hoc_phi(hoc_phi: list[int]) -> int:
    return sum(hoc_phi)
```

In a model where the integer list is not concurrently mutated, this function writes nothing externally, leaves the list unchanged, and only computes the sum. It is convenient for testing and reasoning.

By contrast:

```python
so_lan_goi = 0


def dem_lan_goi() -> int:
    global so_lan_goi
    so_lan_goi += 1
    return so_lan_goi


print(dem_lan_goi())  # 1
print(dem_lan_goi())  # 2
```

`dem_lan_goi` depends on external state and mutates that state. This is an **impure function (with side effects)**; this is not inherently wrong, but the contract must declare it clearly.

### 8.1. Typical Side Effects

- Printing to screen, writing logs, sending emails.
- Mutating a list/dict or object received as an argument.
- Writing files or modifying global variables.
- Sending HTTP requests, reading/writing databases.
- Reading the current time or drawing random numbers from an external source.

A function can both return a value and create side effects. For example, `ghi_dang_ky(...)` might return a record ID after writing to a DB. **Having a `return` does not mean a function is pure.**

### 8.2. Separating Computation from I/O for Testability

Suppose the requirement is: receive completed lesson count, compute ratio, and send an API response. We can separate:

```mermaid
flowchart LR
    A["HTTP / CLI / DB read"] --> B["Validate input data"]
    B --> C["Pure computation function: calculate ratio"]
    C --> D["Format return data"]
    D --> E["HTTP response / UI"]
```

Computation logic is written as an independent function without calling the network:

```python
def xay_dung_tien_do(da_xong: int, tong_bai: int) -> dict[str, object]:
    ty_le = tinh_ty_le_hoan_thanh(da_xong, tong_bai)
    return {
        "completed": da_xong,
        "total": tong_bai,
        "ratio": ty_le,
        "is_complete": tong_bai > 0 and da_xong == tong_bai,
    }


print(xay_dung_tien_do(3, 4))
# {'completed': 3, 'total': 4, 'ratio': 0.75, 'is_complete': False}
```

This function uses `tinh_ty_le_hoan_thanh` defined in Section 4 while setting the rule that **a course with no lessons yet is not considered complete**. This is an illustrative business choice; other products may interpret it differently.

An API can read data from a DB, call this function, and serialize to JSON. If the network fails or the DB is unavailable, that is an **I/O layer issue**, not evidence that the ratio formula is wrong.

## 9. Functions with Flexible Argument Counts

Not every function has a fixed number of arguments. Python provides `*args` and `**kwargs` syntax to accept additional arguments.

### 9.1. `*args`: Collecting Positional Arguments into a Tuple

```python
def tinh_tong_nhieu(*numbers: int) -> int:
    return sum(numbers)


print(tinh_tong_nhieu())         # 0
print(tinh_tong_nhieu(1, 2, 3))  # 6
```

`numbers` is a tuple inside the function body. The name `args` is only a **naming convention**; the `*` in the definition is the syntax governing how arguments are received.

### 9.2. `**kwargs`: Collecting Keyword Arguments into a Dict

```python
def tao_thong_tin(**fields: object) -> dict[str, object]:
    return dict(fields)


record = tao_thong_tin(course_id=7, title="CS", active=True)
print(record["course_id"])  # 7
```

`fields` is a dict with **string keys** from the keyword argument names. This is convenient for passing flexible options, yet easily hides misspelled field names and makes contracts harder to check statically. For business data with a fixed schema, **explicit parameters or structured data classes** are usually clearer.

### 9.3. Unpacking Arguments at Call Sites

```python
def toa_do(x: int, y: int) -> tuple[int, int]:
    return x, y


point = [3, 5]
print(toa_do(*point))  # (3, 5)

params = {"x": 3, "y": 5}
print(toa_do(**params))  # (3, 5)
```

At a call site:

- `*sequence` unpacks elements as **positional arguments**.
- `**mapping` unpacks **name → value** pairs as keyword arguments.

If keyword names do not match parameters or a parameter is supplied twice, the call can raise `TypeError`.

## 10. Positional-Only and Keyword-Only Parameters

Python can use `/` and `*` to declare **how arguments may be passed**:

```python
def cat_doan(
    data: list[int],
    start: int = 0,
    /,
    *,
    end: int | None = None,
) -> list[int]:
    if end is None:
        end = len(data)
    if not 0 <= start <= end <= len(data):
        raise ValueError("Requires 0 <= start <= end <= len(data)")
    return data[start:end]


print(cat_doan([10, 20, 30], 1, end=3))  # [20, 30]

# Wrong: data and start are positional-only.
# cat_doan(data=[10, 20, 30], start=1, end=3)

# Wrong: end is keyword-only.
# cat_doan([10, 20, 30], 1, 3)
```

Meaning:

- Parameters **before `/`** can only be passed **positionally**.
- Parameters **after a standalone `*`** can only be passed **by keyword**.
- Parameters between the two markers (if any) can be passed either positionally or by keyword.

In this example, `start` may be omitted because it defaults to 0, but if passed, it must be positional. Checking bounds before slicing helps preserve the contract of **not silently clamping** when `end` exceeds data length.

Not every function needs these two markers. They are helpful when authors want to **stabilize an interface**, improve readability, or prevent accidentally passing critical options positionally.

## 11. Functions as Values: Passing, Storing, and Returning Another Function

In Python, functions are **first-class objects**: they can be assigned to variables, stored in data structures, passed as arguments, and returned from other functions.

### 11.1. Passing a Function to Specify Sort Criteria

```python
courses = [
    {"id": 8, "title": "Algorithms", "lessons": 12},
    {"id": 7, "title": "Data Models", "lessons": 6},
    {"id": 9, "title": "Logic", "lessons": 12},
]


def khoa_sap_xep(course: dict) -> tuple[int, int]:
    return (-course["lessons"], course["id"])


result = sorted(courses, key=khoa_sap_xep)
print([c["id"] for c in result])  # [8, 9, 7]
```

`sorted` accepts `khoa_sap_xep` as its `key` argument and calls it to obtain sort keys. `khoa_sap_xep` itself **does not sort data**; it only returns the criterion.

Here, `-course["lessons"]` sorts lesson counts descending, while `course["id"]` breaks ties by ascending ID. Hence when two courses both have 12 lessons, ID 8 precedes ID 9.

### 11.2. `lambda` for Simple Functions

You can write:

```python
result = sorted(
    courses,
    key=lambda c: (-c["lessons"], c["id"]),
)
```

`lambda` creates an anonymous function suitable for short expressions. If logic is long, has multiple conditions, needs documentation, or needs separate testing, **`def` with a meaningful name** is usually easier to maintain.

### 11.3. Distinguishing Passing a Function from Calling a Function

```python
def binh_phuong(x: int) -> int:
    return x * x


f = binh_phuong      # f is a reference to the function.
print(f(4))          # 16 - calling through f.
print(binh_phuong(4))  # 16 - direct call.
```

`binh_phuong` is a **function object**, whereas `binh_phuong(4)` is **the result of calling the function with argument 4**. Confusing the two often causes errors when passing callbacks or `key` functions to libraries.

## 12. Recursion: A Function Calling Itself and Call Limits

**Recursion** is a technique where a function solves a problem by calling itself on **subproblems**. To be correct and terminate, it needs:

1. **Base case:** can return directly without further recursive calls.
2. **Recursive step:** transitions to an appropriate subproblem.
3. **Progress quantity:** calls move toward the base case.

Factorial example:

$$
0!=1,\qquad n!=n\cdot(n-1)!\quad(n\ge1).
$$

```python
def giai_thua(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")
    if n == 0:
        return 1
    return n * giai_thua(n - 1)


print(giai_thua(0))  # 1
print(giai_thua(4))  # 24
```

### 12.1. Tracing `giai_thua(3)`

```text
giai_thua(3)
  calls giai_thua(2)
    calls giai_thua(1)
      calls giai_thua(0) -> 1
    returns 1 * 1 = 1
  returns 2 * 1 = 2
returns 3 * 2 = 6
```

Each call has its own **set of parameter bindings and local state**. The `giai_thua(3)` call does not have its parameter `n` overwritten to 0 when the child call runs; it waits for the child call's result and multiplies by 3.

### 12.2. Recursion vs. Iteration

An iterative version:

```python
def giai_thua_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n must be a non-negative integer")

    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
```

Both functions produce the same output on the defined domain. Under a model treating multiplication as constant cost, both take **`O(n)` time**. The recursive version uses **`O(n)` call stack space**; the iterative version uses **`O(1)` control variables**, excluding the memory to represent very large result integers.

In Python, recursion depth is bounded and **you should not expect tail-call optimization**. For large `n`, iteration is usually preferable. When accounting for exact big-integer arithmetic, multiplication cannot be treated as constant time; the simple Big-O above is only a basic operation-count model.

## 13. Composing Functions to Build a Small Workflow

A workflow should not be crammed into one function if steps have **distinct responsibilities**. For example, compute a learner's progress from required lesson IDs and completed lesson IDs.

**Illustrative contract:** each lesson ID is treated as a distinct element; lessons outside the required set **do not increase progress**; a course with no lessons yet has ratio 0 and is not yet considered complete.

### 13.1. Splitting Small Functions with Clear Results

```python
def dem_bai_da_xong(
    bai_bat_buoc: set[int],
    bai_da_xong: set[int],
) -> int:
    return len(bai_bat_buoc & bai_da_xong)


def tinh_tien_do_tu_tap(
    bai_bat_buoc: set[int],
    bai_da_xong: set[int],
) -> dict[str, object]:
    total = len(bai_bat_buoc)
    done = dem_bai_da_xong(bai_bat_buoc, bai_da_xong)
    return xay_dung_tien_do(done, total)


required = {71, 72, 73}
completed = {71, 73, 99}

print(tinh_tien_do_tu_tap(required, completed))
# {'completed': 2, 'total': 3, 'ratio': 0.6666666666666666,
#  'is_complete': False}
```

This example calls `dem_bai_da_xong` and `xay_dung_tien_do`, where `xay_dung_tien_do` in turn calls `tinh_ty_le_hoan_thanh` from earlier. Data flow can be depicted as:

```mermaid
flowchart TD
    A["required and completed"] --> B["dem_bai_da_xong()"]
    A --> C["total = len(required)"]
    B --> D["done = completed required lessons"]
    C --> E["xay_dung_tien_do(done, total)"]
    D --> E
    E --> F["tinh_ty_le_hoan_thanh()"]
    F --> G["returned progress dict"]
```

### 13.2. Why Use `set` in This Example?

If the source contains multiple "completed lesson 71" events, counting every event could push progress above the total. For the requirement **count distinct lessons**, a set accurately models **ID uniqueness**.

However, if business rules need to track **retry counts** or **submission history**, event records must be stored separately; a set does not replace a history log.

### 13.3. Limits at System Boundaries

The example function does not verify whether IDs exist in the DB. It assumes the two ID sets were constructed from trusted data under system policy. If inputs arrive from external JSON over a network, the API layer must **check types, sizes, access permissions, and contents** before building sets and calling business logic.

DB reads, timeouts, user authentication, and HTTP response serialization should live in an appropriate **orchestration layer**, avoiding mixing too many reasons to change into a progress-calculation function.

## 14. The Cost of a Function Call Is Not Just "One Operation"

When analyzing algorithms, a function called multiple times can **accumulate large total cost**, even if its body looks short.

Example:

```python
def tong_ds(values: list[int]) -> int:
    return sum(values)


data = list(range(1000))
result = tong_ds(data)
```

With a list of length `n`, `sum(values)` must read and add every element, so time cost is **`O(n)`** under a constant-time addition/access model. You cannot treat `tong_ds(data)` as `O(1)` simply because the function is one line.

### 14.1. When a Function Is Called Inside a Loop

```python
def tong_tat_ca_tien_to(a: list[int]) -> list[int]:
    result = []
    for end in range(1, len(a) + 1):
        result.append(sum(a[:end]))
    return result
```

If the list has length `n`, each iteration creates a prefix slice of length `end` and sums it. Total work:

$$
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2).
$$

A better approach keeps a running sum:

```python
def tong_tien_to_tuyen_tinh(a: list[int]) -> list[int]:
    result = []
    running = 0
    for x in a:
        running += x
        result.append(running)
    return result


print(tong_tien_to_tuyen_tinh([2, 3, 5]))  # [2, 5, 10]
```

The second function uses **`O(n)` time** and `O(n)` space for the output list. Lesson: **function names hide implementation details**, yet anyone analyzing cost must still account for the inner work when evaluating performance.

### 14.2. When Do You Need to Benchmark Performance?

Big-O describes cost growth with `n` inside a model. Actual wall-clock time is also shaped by interpreter overhead, memory, I/O, caches, and OS activity. For functions calling a DB or network, **external latency** can dwarf the cost of a few Python statements. Combine algorithmic analysis with measurement in the target environment—never infer milliseconds from line count.

## 15. Designing Testable and Maintainable Functions

### 15.1. Each Function Should Have a Clear Responsibility

These names suggest their responsibilities:

| Name | Contract to specify |
| --- | --- |
| `kiem_tra_du_dieu_kien(diem, nguong)` | Returns Boolean; domain of score and threshold |
| `tinh_ty_le_hoan_thanh(done, total)` | Returns ratio; handling of `total=0` |
| `lay_hoc_vien_theo_id(id)` | Does it query DB? What if not found? |
| `luu_dang_ky(enrollment)` | Side effects? Requires a transaction? |
| `sap_xep_bai_hoc(rows)` | Returns a new list or sorts in place? Order by which column? |

A function named `xu_ly_du_lieu` reveals nothing about its result or side effects. Choose names so readers can **predict intent**, then confirm with documentation and tests.

### 15.2. Docstrings Describing Important Behavior

```python
def gioi_han_diem(diem: int, min_diem: int, max_diem: int) -> int:
    """Clamp score into the closed interval [min_diem, max_diem].

    Requires: min_diem <= max_diem.
    Does not mutate arguments; returns an integer.
    """
    if min_diem > max_diem:
        raise ValueError("Invalid interval")
    return min(max(diem, min_diem), max_diem)


print(gioi_han_diem(120, 0, 100))  # 100
print(gioi_han_diem(-5, 0, 100))   # 0
```

This docstring describes **the meaning of both endpoints** and the error case—far more valuable than repeating the body's syntax in prose.

### 15.3. Unit-Testing Pure Functions Independently

```python
def kiem_thu_ty_le() -> None:
    assert tinh_ty_le_hoan_thanh(0, 0) == 0.0
    assert tinh_ty_le_hoan_thanh(0, 4) == 0.0
    assert tinh_ty_le_hoan_thanh(2, 4) == 0.5
    assert tinh_ty_le_hoan_thanh(4, 4) == 1.0

    try:
        tinh_ty_le_hoan_thanh(5, 4)
    except ValueError:
        pass
    else:
        raise AssertionError("Missing error when completed exceeds total")
```

The example uses `assert` to demonstrate test conditions. When Python runs in optimized mode, `assert` statements can be disabled; **never use `assert` in place of mandatory validation in production applications**.

### 15.4. Choosing Boundary Cases

A test suite should include:

- **Empty input** or total equal to 0.
- **Single element**, smallest/largest valid values.
- Values **just below, right at, and just above thresholds**.
- **Wrong types**, negative numbers, out-of-bounds values.
- Mutable objects **passed repeatedly across calls**.
- A sequence of consecutive calls to detect **unintended retained state**.

Finite testing helps uncover bugs; **precondition–postcondition reasoning** explains why the algorithm is right across the entire defined domain.

## 16. Common Errors

| Error | Consequence | How to handle |
| --- | --- | --- |
| Confusing parameter with argument | Misexplaining data received at a call | Distinguish definition from call site |
| Confusing `print` and `return` | Function prints yet caller gets `None` | Return data via `return`; print at UI layer |
| Missing a `return` branch | Some cases unexpectedly return `None` | Trace all control paths and postconditions |
| Swapping two same-typed arguments | Syntactically valid calculation with wrong meaning | Use keyword arguments or distinct types/objects |
| Mutable default `[]` | Data from earlier calls appears in later ones | Use `None`/sentinel and create inside function |
| Thinking `x = ...` changes caller's variable | External result unchanged | Distinguish local name binding from mutating an object |
| Accidentally mutating input list/dict | Function has undocumented side effects | Return a new object or document mutation clearly |
| Using `.get(key) is None` to conclude key is absent | Cannot distinguish `None` value from missing key | Use `key in mapping` or a sentinel |
| Treating type annotations as runtime type checks | Invalid data can enter logic | Validate at boundaries |
| Reading hidden global variables in a function | Hard to reproduce results and test | Pass dependencies via parameters when suitable |
| Recursion missing base case | Infinite recursion or stack limit reached | Identify progress measure |
| Treating function calls as always `O(1)` | Underestimates inner loops/I/O | Analyze body and callee costs |
| Catching all exceptions and returning normal values | Hides data or infrastructure failures | Only handle errors with a clear policy |
| Function name hides side effects | Callers unaware the function mutates state | Name/document contract and separate layers |

## 17. Practice Exercises with Suggested Answers

### Exercise 1 — Identifying Parameters and Arguments

Given:

```python
def tinh_tich(a, b):
    return a * b

ket_qua = tinh_tich(6, 7)
```

Identify the function name, parameters, arguments, and value of `ket_qua`.

**Answer:** function name `tinh_tich`; parameters `a` and `b`; arguments `6` and `7`; return value `42`, assigned to `ket_qua`.

### Exercise 2 — `print` vs. `return`

Two functions:

```python
def f(x):
    print(x + 1)


def g(x):
    return x + 1
```

What happens when running `a=f(4)` and `b=g(4)`?

**Answer:** `f(4)` prints `5` but returns `None`, so `a is None`. `g(4)` prints nothing itself, and `b=5`.

### Exercise 3 — Positional and Keyword Arguments

For `def hieu(a, b): return a-b`, find the results of `hieu(10,3)` and `hieu(b=3,a=10)`. Is `hieu(10,a=4,b=2)` valid?

**Answer:** the first two calls both return `7`. The last call is invalid because parameter `a` receives two arguments.

### Exercise 4 — Mutable Default Values

Explain why two calls `them_sai("A")` and `them_sai("B")` from Section 5 can return non-independent lists. Rewrite using `None`.

**Hint:** the default list is created when the function is defined and then reused. The correct version creates a new list inside the function when `items is None`.

### Exercise 5 — Rebinding or Mutation?

Predict the output:

```python
def a(ds):
    ds.append(4)


def b(ds):
    ds = [9]


x = [1, 2]
a(x)
b(x)
print(x)
```

**Answer:** `[1,2,4]`. Function `a` mutates the shared list; function `b` only rebinds its local parameter name.

### Exercise 6 — Scope and Closures

With `kiem_tra_60 = tao_bo_kiem_tra(60)` from Section 7, compute `kiem_tra_60(60)` and `kiem_tra_60(59)`. Why is the threshold value still usable after `tao_bo_kiem_tra` finishes?

**Answer:** results are `True` and `False`, respectively. The returned function retains the required binding from the enclosing scope via a **closure**.

### Exercise 7 — Designing a Ratio Contract

A function takes completed lesson count and total lesson count. State the preconditions, postconditions, handling when total is 0, and an example response when `da_xong > tong_bai`.

**Hint:** require `0 ≤ da_xong ≤ tong_bai`; if `tong_bai>0` return `da_xong/tong_bai` in `[0,1]`. For total 0, choose an explicit business rule; the version in the lesson returns 0.0. When completed exceeds total, raise `ValueError`.

### Exercise 8 — Functions Taking Functions

Write a `sorted` call to sort integers by **ascending absolute value**, using `abs` as the `key` argument. What does `[-7, 2, -1]` produce?

**Answer:**

```python
print(sorted([-7, 2, -1], key=abs))  # [-1, 2, -7]
```

`abs` is the function object passed in, not a call `abs()` with no arguments.

### Exercise 9 — Recursion and Termination

Trace `giai_thua(3)` and identify the quantity ensuring recursion terminates. What happens if the `n==0` case is removed?

**Answer:** `giai_thua(3)` calls 2, 1, 0 and returns upward `1,1,2,6`. With `n≥0`, the parameter decreases by 1 and eventually hits 0. Without a base case, calls continue indefinitely per the formula until hitting the recursion limit or another error.

### Exercise 10 — Cost of Nested Function Calls

`tong_tat_ca_tien_to` in Section 14 calls `sum(a[:end])` as `end` goes from 1 to `n`. Compute the total number of elements summed in the simple model and compare with the running-sum version.

**Answer:** the first version sums a total of `n(n+1)/2=\Theta(n^2)` elements across calls; the running-sum version inspects each element once, taking `\Theta(n)` time in the basic model.

### Exercise 11 — Separating Logic from the Database

An endpoint reads a learner from the DB, computes progress, logs, and returns JSON. Propose two or three functions with separated responsibilities so the computation can be tested without a real DB.

**Hint:** `lay_du_lieu_tien_do(hoc_vien_id)` performs I/O; `tinh_tien_do_tu_tap(required, completed)` computes purely and returns a dict; the endpoint layer validates, coordinates I/O, and serializes the response. Query errors and access permissions must be handled at appropriate boundaries.

### Exercise 12 — Keyword-Only Parameter Design

Define a function taking `price` and discount percentage `discount_percent` such that the discount percentage **must be passed by keyword**. Write one valid call and one invalid call.

**Hint:**

```python
def tinh_gia_sau_giam(price: float, *, discount_percent: float) -> float:
    if price < 0 or not 0 <= discount_percent <= 100:
        raise ValueError("Invalid price or discount percentage")
    return price * (1 - discount_percent / 100)


print(tinh_gia_sau_giam(100, discount_percent=20))  # 80.0
# tinh_gia_sau_giam(100, 20)  # TypeError
```

## 18. Checklist Before Shipping a Function to Production

1. **Purpose:** does the function name reflect the exact task and boundary of responsibility?
2. **Parameters:** what is each parameter's meaning, type, whether required, and default?
3. **Arguments:** are passing order and keyword names clear, avoiding duplicate/missing arguments?
4. **Output:** does the function **return a value** or only produce side effects? Does it distinguish `None` from 0/empty/not found?
5. **Control paths:** does every normal execution path satisfy the postcondition?
6. **Mutable data:** is the function allowed to mutate input lists/dicts/objects; do callers understand that?
7. **Defaults:** are mutable objects avoided as default values when sharing is unintended?
8. **Scope:** are there global dependencies, closures, or hidden state that need to be documented?
9. **Contract:** are preconditions, postconditions, exceptions, and boundary cases defined?
10. **I/O:** is computation separated from queries, network, files, and logging when independent testing is needed?
11. **Cost:** have you accounted for work inside callees and call counts, rather than just counting lines?
12. **Testing:** have you tested empty, single-element, exact-threshold, wrong-type, error, and repeated consecutive calls?
13. **Compatibility:** if renaming parameters, changing defaults, or changing return type, are existing callers affected?

**Key takeaway:** a **parameter** is an input name in a function definition; an **argument** is the data supplied at call time; **`return`** passes a result back to the caller, distinct from `print` and distinct from side effects. A useful function does more than "just run"—it has a **clear contract**, handles boundaries properly, is transparent about mutation and I/O, and is reusable and testable. Decomposing processing rules into functions is the foundation for building algorithms, data structures, and programs that operate reliably across operating systems, networks, and databases.
