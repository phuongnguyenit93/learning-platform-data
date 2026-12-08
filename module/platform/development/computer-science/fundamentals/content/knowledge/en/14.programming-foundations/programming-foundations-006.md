# Name Scope, Name Shadowing, and Data Lifetime

> **Chapter:** Programming Foundations  
> **Focus:** Understanding where names are defined and resolved, why identical names can refer to different values, how nested functions retain state, and why an object or resource can outlive the variable name appearing in source code. Primary examples use Python 3; other languages have their own rules.

Suppose a library management program has a variable `so_sach = 10`. A function also uses the name `so_sach` for a temporary value:

```python
so_sach = 10


def in_ton_kho() -> int:
    so_sach = 3
    return so_sach


assert in_ton_kho() == 3
assert so_sach == 10
```

Why do two names both written `so_sach` hold different values? And if the function returns a list instead of an integer, does that list disappear when the function finishes?

To answer, distinguish **three issues**:

1. **Scope:** where in the program a name can be referenced.
2. **Binding** and **shadowing:** which object a name is bound to, and how a name in a closer scope can make an outer name harder to access.
3. **Lifetime:** how long an object or resource continues to exist or remain usable.

These issues are related yet **not identical**. A local name can leave scope while the object it once pointed to stays alive because it was returned or captured in a closure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **name**, **value**, **object**, **scope**, **binding**, **lifetime**, and **side effects**.
2. Predict how Python resolves names using the **LEGB** rule: Local, Enclosing, Global, Builtins.
3. Explain when a name inside a function is local and why `UnboundLocalError` can occur.
4. Identify **name shadowing**, especially when a local name collides with an outer name or a built-in function name.
5. Use `global` and `nonlocal` with accurate semantics, understanding their implications for state management.
6. Explain **closures**, **late binding** behavior, and how to maintain state without global variables.
7. Distinguish **rebinding a name** from **mutating a mutable object** when multiple names reference the same object.
8. Explain why `del` does not always destroy an object immediately, and why lifetimes of **files, locks, and network connections** must be managed separately from variables.
9. Detect bugs caused by shared state in functions, classes, multithreaded programs, and asynchronous tasks.
10. Apply tests, invariants, and design principles to restrict state scope, reduce resource leaks, and make programs easier to reason about.

## 2. Names, Bindings, and Objects: Three Layers Not to Mix

Consider:

```python
ma_sach = "BK-127"
so_luong = 5
danh_sach = ["BK-127", "BK-128"]
```

Here:

- `ma_sach`, `so_luong`, and `danh_sach` are **names**.
- `"BK-127"`, `5`, and the list are the **objects/values** being manipulated.
- `=` creates or changes the **binding between a name and an object** in the appropriate scope.

Conceptual model:

```text
Name environment:
    ma_sach   ──────> str object "BK-127"
    so_luong  ──────> int object 5
    danh_sach ──────> list object ["BK-127", "BK-128"]
```

A name **is not** the object itself. Changing which object a name references does not automatically change the old object.

### 2.1. Two Names Can Point to the Same Object

```python
a = ["A", "B"]
b = a

assert b is a
assert b == ["A", "B"]

b.append("C")
assert a == ["A", "B", "C"]
```

`b = a` does not copy the list. Both names reference one list; `b.append` mutates the list, so reading via `a` also sees the change.

### 2.2. Rebinding a Name Does Not Necessarily Modify the Old Object

```python
a = ["A", "B"]
b = a
b = ["X"]

assert a == ["A", "B"]
assert b == ["X"]
assert a is not b
```

`b = ["X"]` binds `b` to a new list; the old list is still referenced by `a`.

### 2.3. Scope Is a Name-Visibility Rule, Not a Memory Location

A name may have function-local scope, yet the object it points to may:

- Be a newly created object inside the function.
- Be an existing object passed in via a parameter.
- Be an object referenced simultaneously by multiple names in different scopes.

Therefore, "local variable" does not mean "the data it points to has only one copy, is used by only one function, or definitely disappears when the function finishes."

## 3. What Is Name Scope?

**Scope** describes the region of a program where a name is resolved under language rules. A **namespace** is a mapping from names to bindings, such as a module's namespace or a function call's namespace.

In this example:

```python
nguong_mac_dinh = 5


def co_du_sach(so_ban: int) -> bool:
    nguong_tam = nguong_mac_dinh
    return so_ban >= nguong_tam


assert co_du_sach(7) is True
assert co_du_sach(3) is False
```

- `nguong_mac_dinh` is assigned at the **module** level.
- `so_ban` is a **parameter**, acting as a local name for each call.
- `nguong_tam` is assigned **inside the function**, so it is a local name of the function.
- The function can still read `nguong_mac_dinh` from the module because no corresponding local name shadows it.

### 3.1. Lexical Scope vs. Dynamic Scope

In most Python cases, nested functions use **lexical/static scoping**: where the function **is defined in source code** determines which outer scopes it can reference.

Example:

```python
ten = "module"


def tao_ham():
    ten = "bao quanh"

    def doc_ten():
        return ten

    return doc_ten


ham = tao_ham()
assert ham() == "bao quanh"
```

When `ham()` is called outside `tao_ham`, it still reads the value from **the enclosing function scope at definition time**, rather than automatically reading `ten="module"` at the call site.

Conversely, in a language or mechanism using **dynamic scoping**, name lookup can depend on the active call chain. Do not apply "the function picks the nearest variable on the call stack" to Python closures.

### 3.2. Lifetime Is Not Scope

A name `x` inside a function can typically only be looked up directly inside that function. Yet if the function returns the object:

```python
def tao_danh_sach() -> list[int]:
    temp = [1, 2, 3]
    return temp


ket_qua = tao_danh_sach()
assert ket_qua == [1, 2, 3]
```

After `tao_danh_sach()` finishes, the name `temp` is no longer active as a local variable of that completed call; **the list still exists** because `ket_qua` holds a reference to it.

This is a recurring distinction throughout the lesson: **scope tells where a name can be resolved; object lifetime depends on how the object is retained and managed**.

## 4. Python's LEGB Rule

To look up a name in an expression inside a function, the introductory **LEGB** rule is:

1. **L — Local:** the local scope of the currently executing function.
2. **E — Enclosing:** enclosing function scopes in lexical order, from inner to outer.
3. **G — Global:** the namespace of the module where the function was defined.
4. **B — Builtins:** built-in names such as `len`, `sum`, `print`.

```mermaid
flowchart TD
    N["Look up a name inside a function"] --> L{"Local binding exists?"}
    L -- "Yes" --> RL["Use local name"]
    L -- "No" --> E{"Binding in Enclosing?"}
    E -- "Yes" --> RE["Use enclosing function name"]
    E -- "No" --> G{"Binding in module?"}
    G -- "Yes" --> RG["Use module name"]
    G -- "No" --> B{"Built-in name exists?"}
    B -- "Yes" --> RB["Use builtin"]
    B -- "No" --> ERR["NameError"]
```

The flowchart helps remember **lookup order**. However, how Python determines which names are *local* depends on assignment syntax across the entire function body; a name classified as local that does not yet have a value can raise `UnboundLocalError` rather than falling back to outer scopes.

### 4.1. Illustrating All Four Levels

```python
nguon = "global"


def ben_ngoai():
    nguon = "enclosing"

    def ben_trong():
        nguon = "local"
        return nguon

    return ben_trong()


assert ben_ngoai() == "local"
assert nguon == "global"
assert len([1, 2]) == 2  # len: built-in name if not shadowed.
```

If you remove the local assignment in `ben_trong`, the function finds `nguon` in enclosing and gets `"enclosing"`. If you also remove the enclosing binding, it looks further in the module and gets `"global"`.

### 4.2. The Global Namespace Belongs to the **Defining Module**

In Python, `global` does not mean "every module in the application shares one variable." A function looks up names in the namespace of **the module containing the function definition**, not automatically picking up identically spelled names in whichever module calls it.

When splitting a program across modules, modules can have distinct `config` names. Writing `global config` in module A only permits assigning to `config` in **module A**, without automatically modifying `config` in other modules.

### 4.3. LEGB Is a Baseline Model, Not Comprehensive for All Syntax

**Class** bodies, **comprehensions**, **exception handlers**, and **assignment expressions** have their own detailed rules. LEGB is great for understanding nested functions, but should not replace checking exact syntax semantics.

## 5. Local Variables, Parameters, and `UnboundLocalError`

### 5.1. Each Function Call Has Its Own Local Bindings

```python
def tinh_thue(gia: int, ty_le: float) -> float:
    tien_thue = gia * ty_le
    return tien_thue


assert tinh_thue(100, 0.1) == 10.0
assert tinh_thue(200, 0.1) == 20.0
```

`gia`, `ty_le`, and `tien_thue` are local names in each call. Two calls can coexist concurrently in recursive or async scenarios; do not treat them as one shared storage cell merely because they share names.

### 5.2. Assigning Inside a Function Makes Python Classify the Name as Local

Consider:

```python
so_ban = 10


def tang_sai():
    so_ban = so_ban + 1
    return so_ban
```

Calling `tang_sai()` raises `UnboundLocalError`. Why?

- Inside the function body there is an assignment `so_ban = ...`.
- When analyzing the function, Python treats `so_ban` as a **local name**, unless there is an appropriate scope declaration.
- Yet when evaluating the right-hand side `so_ban + 1`, that local name **has not been assigned a value yet**.
- Hence Python **does not automatically fall back to the global name** with the same spelling.

The issue is not whether the global exists; the issue is that a local name **is read before having a valid binding**.

### 5.3. An Assignment in One Branch Still Affects the Whole Function

```python
x = 99


def doc_x(co_gan: bool) -> int:
    if co_gan:
        x = 5
    return x
```

`doc_x(True)` returns 5; `doc_x(False)` raises `UnboundLocalError`. Even though the assignment branch does not execute, **the presence of the assignment in the function body** makes `x` local.

**The fix** is not necessarily `global`. If `x` is genuinely local state, ensure every path that reads it assigns it first:

```python
def doc_x_an_toan(co_gan: bool) -> int:
    x = 0
    if co_gan:
        x = 5
    return x


assert doc_x_an_toan(True) == 5
assert doc_x_an_toan(False) == 0
```

If you want to read module configuration without mutating it, avoid assigning to that name inside the function; if you want to change external state, design clearly who owns the state.

### 5.4. Parameters Are Not Global Variables

```python
nguong = 5


def du_quyen(nguong: int) -> bool:
    return nguong > 0


assert du_quyen(10) is True
assert du_quyen(0) is False
assert nguong == 5
```

Parameter `nguong` is local to the call, **shadowing** `nguong` at module level. Passing `10` does not change the module variable to 10.

### 5.5. Initialize Before Use

Do not rely on "there is a variable of the same name higher up in the file" to patch an uninitialized local. Distinguish clearly:

- Truly **local** variables: initialize on every path leading to a read.
- Truly **shared state**: establish ownership and synchronization mechanisms.
- Variables needed only as **inputs**: pass via parameters.

In code with many branches, using parameters and returning new values usually keeps state flow easier to verify than silently mutating names in outer scopes.

## 6. Name Shadowing

**Name shadowing** occurs when a name in a closer scope prevents lookups of the same spelling from reaching an outer name in the usual way.

### 6.1. Shadowing Between Module and Function

```python
ti_le_giam = 0.1


def tinh_tien(gia: float) -> float:
    ti_le_giam = 0.2
    return gia * (1 - ti_le_giam)


assert tinh_tien(100.0) == 80.0
assert ti_le_giam == 0.1
```

`ti_le_giam` inside the function does not change the module value. This can be **intentional** (each function has its own parameter/setting) or a bug if the developer thought they were updating a shared variable.

### 6.2. Shadowing Built-in Names

A common bug is naming a variable after a built-in function:

```python
def tong_sach(so_luong: list[int]) -> int:
    sum = 0
    for x in so_luong:
        sum += x
    return sum
```

This function computes its own sum; however, inside it, `sum` is now an **integer variable**. If `sum([1,2])` is called afterward in the same scope, the program hits `TypeError` trying to call an integer like a function.

Better name:

```python
def tong_sach_an_toan(so_luong: list[int]) -> int:
    tong = 0
    for x in so_luong:
        tong += x
    return tong


assert tong_sach_an_toan([2, 3, 4]) == 9
```

Built-in names easily shadowed by accident: `list`, `dict`, `str`, `set`, `len`, `sum`, `max`, `min`, `id`, `input`, `type`.

### 6.3. Shadowing Is Not Rebinding

```python
status = "module"


def f():
    status = "local"  # Creates a local binding.
    return status


assert f() == "local"
assert status == "module"
```

Reassigning `status` **in the same scope** changes the existing name in that scope. When a function creates a local with the same name as a global, those are **two bindings in two different scopes**.

### 6.4. Why Shadowing Is Sometimes Useful

We do not have to invent project-wide unique variable names everywhere. An independent function can use `index` or `value` as parameters without worrying about every name in other modules.

Narrow scope permits **reusing locally meaningful names**, avoiding managing one giant global namespace. The goal is avoiding shadowing that causes readers or tools to **confuse which object is used**, especially with built-in names or critical state names.

## 7. The `global` Keyword: Assigning to a Module Name

Normally, assignment inside a function creates a local binding. To **rebind a name in the module namespace where the function is defined**, Python provides `global`.

```python
so_lan_truy_cap = 0


def ghi_nhan_truy_cap() -> None:
    global so_lan_truy_cap
    so_lan_truy_cap += 1


ghi_nhan_truy_cap()
ghi_nhan_truy_cap()
assert so_lan_truy_cap == 2
```

Declaring `global so_lan_truy_cap` tells Python that reads/assignments of this name inside the function refer to **the module-level name**, without creating a new local.

### 7.1. Reading a Global Does Not Require `global` If You Do Not Rebind It

```python
THUE_SUAT = 0.1


def tinh_thue(gia: float) -> float:
    return gia * THUE_SUAT


assert tinh_thue(200.0) == 20.0
```

The function only **reads** module name `THUE_SUAT`. Since there is no assignment to that name inside the function, Python resolves it at G in LEGB.

### 7.2. `global` Does Not Make Operations Concurrency-Safe

`so_lan_truy_cap += 1` involves reading, computing, and updating; `+=` does not guarantee an **atomic** operation when multiple agents execute interleaved.

If a counter carries business significance or must be accurate across multiple threads/processes, choose an appropriate synchronization or storage mechanism, such as an in-process lock, database counter, or coordinator service.

### 7.3. Why Global State Is Hard to Test

Suppose one test calls `ghi_nhan_truy_cap()` and expects the counter to equal 1. If another test called it earlier, the value might be 5. Results depend on **test execution order**.

A state-decoupled design:

```python
def tang_bo_dem(hien_tai: int) -> int:
    return hien_tai + 1


assert tang_bo_dem(0) == 1
assert tang_bo_dem(5) == 6
```

`tang_bo_dem` mutates no external state, making it easy to test in isolation. In a real application, **persisting the result** still requires a clear owner and proper synchronization.

### 7.4. A Note When Splitting Modules

Suppose module A defines `counter`, and module B runs `from A import counter`. The name `counter` in B initially binds to **the object that `A.counter` referenced at import time**. If A later rebinds `counter` to a different integer, the imported name in B does not automatically rebind along with it.

When you genuinely need to observe module A's current state, accessing via the **module object**, such as `A.counter`, expresses intent more clearly than copying a single name binding with `from ... import ...`.

This does not mean every module should hold mutable variables. For complex business state, a dedicated manager object and clear API are usually easier to control.

## 8. The `nonlocal` Keyword: Updating an Enclosing Function's Name

When a function is defined **inside another function**, Python allows `nonlocal` to rebind a name belonging to an **enclosing function scope** that already has a binding.

### 8.1. A Counter Using a Closure

```python
def tao_bo_dem():
    so_lan = 0

    def tang():
        nonlocal so_lan
        so_lan += 1
        return so_lan

    return tang


dem_a = tao_bo_dem()
dem_b = tao_bo_dem()

assert dem_a() == 1
assert dem_a() == 2
assert dem_b() == 1
assert dem_a() == 3
```

Each call to `tao_bo_dem()` creates a separate `so_lan` state. The returned function `tang` can continue reading and assigning `so_lan` of **its corresponding outer call**, even after `tao_bo_dem` has returned.

### 8.2. `nonlocal` Differs from `global`

| Keyword | Where is the name rebound? | Requirement |
| --- | --- | --- |
| No declaration | Function's local name if the function assigns to it. | No external binding required. |
| `global x` | Namespace of the module defining the function. | Can create/assign the name in the module per language rules. |
| `nonlocal x` | Nearest enclosing function scope with an appropriate `x` binding. | Must have a binding in an enclosing function scope; `nonlocal` cannot point directly to module scope. |

Example:

```python
x = "module"


def outer():
    x = "outer"

    def inner():
        nonlocal x
        x = "changed"

    inner()
    return x


assert outer() == "changed"
assert x == "module"
```

Here `inner` modifies `outer`'s name, not module `x`.

### 8.3. When Not to Use `nonlocal`

If a closure has multiple mutable variables, complex update rules, and multiple interacting callers, hiding state inside a nested function can be hard to observe and test.

In that case, use an object with an explicit interface:

```python
class BoDem:
    def __init__(self) -> None:
        self.value = 0

    def tang(self) -> int:
        self.value += 1
        return self.value


dem = BoDem()
assert dem.tang() == 1
assert dem.value == 1
```

Both closures and objects can encapsulate state; choose based on **complexity, extensibility needs, and testability**, not a rigid rule "whenever there is state, use a class."

## 9. Closures: Functions Can Retain Their Enclosing Environment

A **closure** is a function paired with bindings from its **enclosing lexical scope** that it needs. In Python, a nested function can retain references to values via **free variables**.

### 9.1. Generating Functions from Received Parameters

```python
def tao_ham_giam_gia(ti_le: float):
    if not 0 <= ti_le <= 1:
        raise ValueError("Rate must be in [0,1]")

    def ap_dung(gia: float) -> float:
        return gia * (1 - ti_le)

    return ap_dung


giam_10 = tao_ham_giam_gia(0.10)
giam_20 = tao_ham_giam_gia(0.20)

assert giam_10(100.0) == 90.0
assert giam_20(100.0) == 80.0
```

`ap_dung` can be called after `tao_ham_giam_gia` has finished. It still references `ti_le` from the enclosing scope at creation time.

### 9.2. Closures Do Not Automatically Copy Values at Creation Time

A frequent pitfall is **late binding**: free variables are resolved when the closure **executes**, not when the nested function is defined.

```python
def tao_cac_ham_sai():
    ham: list = []
    for i in range(3):
        ham.append(lambda: i)
    return ham


cac_ham = tao_cac_ham_sai()
assert [f() for f in cac_ham] == [2, 2, 2]
```

Why not `[0,1,2]`?

- In Python, a `for` loop inside a function **does not create a new local scope per iteration**.
- All lambdas reference the single binding `i` in the enclosing function scope.
- After the loop finishes, the final value of `i` is 2; all lambdas read that binding when called.

### 9.3. Fix 1: Capture the Value via a Default Parameter

```python
def tao_cac_ham_dung():
    ham: list = []
    for i in range(3):
        ham.append(lambda i=i: i)
    return ham


assert [f() for f in tao_cac_ham_dung()] == [0, 1, 2]
```

The default expression `i=i` is evaluated **when creating the lambda**, binding each value into that function's default parameter. This is concise when the captured values are numbers, strings, or simple immutable objects.

If `i` is a mutable object, the default parameter holds **a reference to that object**, not an automatic deep copy.

### 9.4. Fix 2: Create a New Function Scope for Each Iteration

```python
def tao_ham_cho_gia_tri(x: int):
    def lay():
        return x
    return lay


cac_ham = [
    tao_ham_cho_gia_tri(i)
    for i in range(3)
]

assert [f() for f in cac_ham] == [0, 1, 2]
```

Each call to `tao_ham_cho_gia_tri(i)` creates a **separate** parameter binding `x`, so each closure keeps the right value for that call.

### 9.5. A Closure Can Extend Data Lifetime

```python
def tao_bo_tim_kiem():
    cac_ma = ["BK-127", "BK-128"]

    def co_ma(ma: str) -> bool:
        return ma in cac_ma

    return co_ma


kiem_tra = tao_bo_tim_kiem()
assert kiem_tra("BK-127") is True
assert kiem_tra("BK-999") is False
```

The list `cac_ma` remains **reachable through the closure**, so the object is not discarded just because the outer function exited. If a closure retains a very large dataset, it can keep memory alive longer than intended.

Key takeaway: **object lifetime is determined by remaining reference paths**, not whether the name `cac_ma` can be named directly from outside.

## 10. Loops, Comprehensions, Classes, and Exceptions Have Their Own Scope Rules

The LEGB rule explains nested functions, yet several Python constructs behave differently. In particular, do not apply `{ ... }` block-scoping models from other languages directly to Python.

### 10.1. `if` and `for` Do Not Create New Local Block Scopes

```python
def vi_du_vong_lap() -> int:
    for i in range(3):
        ket_qua = i * 2

    return ket_qua


assert vi_du_vong_lap() == 4
```

Both `i` and `ket_qua` remain usable **in the rest of the function**, because Python does not create a new block scope for each `for` or `if`.

However, there is a trap: if the loop **runs zero times**, a name only assigned inside the loop may have no value yet:

```python
def gia_tri_cuoi(a: list[int]) -> int:
    for x in a:
        cuoi = x
    return cuoi
```

Calling `gia_tri_cuoi([])` raises `UnboundLocalError` because `cuoi` was never assigned. A clearer design:

```python
def gia_tri_cuoi_an_toan(a: list[int]) -> int | None:
    if not a:
        return None
    return a[-1]


assert gia_tri_cuoi_an_toan([]) is None
assert gia_tri_cuoi_an_toan([4, 7]) == 7
```

If `None` can be a valid data value, a real API needs another rule to distinguish "empty list" from "last element is None."

### 10.2. Comprehension Loop Variables Do Not Leak to the Enclosing Scope

In Python 3:

```python
i = 100
binh_phuong = [i * i for i in range(3)]

assert binh_phuong == [0, 1, 4]
assert i == 100
```

The loop variable `i` of a list comprehension has its own scope under Python 3 semantics, not rebinding `i=100` in the enclosing scope. This **differs** from a regular `for` loop in the same scope.

Comprehensions combined with assignment expressions `:=` have specific interaction rules; when combining them, consult the Python specification instead of generalizing naively from `for` loops.

### 10.3. Exception Names Are Cleared After the `except` Block

```python
try:
    int("khong-phai-so")
except ValueError as err:
    thong_bao = str(err)

assert "invalid literal" in thong_bao
```

In Python 3, the name bound via `except ... as err` **is deleted after the `except` block** to avoid retaining unnecessary references to the exception and traceback. Therefore, do not rely on `err` still existing after the block.

If you need details for logging or returning a message, **extract the needed value inside the block**, such as `thong_bao = str(err)`. Do not keep full tracebacks or exception objects indefinitely when only a short description is needed.

### 10.4. A Class Body Is Not an Ordinary Enclosing Scope for Methods

```python
ten = "module"


class Hop:
    ten = "class"

    def doc_ten(self) -> str:
        return ten

    def doc_ten_lop(self) -> str:
        return self.ten


hop = Hop()
assert hop.doc_ten() == "module"
assert hop.doc_ten_lop() == "class"
```

The name `ten` is not declared locally in `doc_ten`, and a method **does not automatically look up names in the class namespace** as an enclosing function. Thus `doc_ten()` resolves `ten` from the module. To read a class or instance attribute, use `self.ten` or the appropriate class reference.

Detailed rules exist for nested classes, comprehensions inside class bodies, and newer language features; this example solely distinguishes **local/global names** from **class/instance attributes**.

## 11. Name Shadowing Is Not the Same as Mutating Shared Objects

Another reasoning error is treating "names in different scopes" as "independent objects."

### 11.1. Function Mutating a Passed List

```python
ma_sach = ["BK-127"]


def them_ma(ds: list[str], ma: str) -> None:
    ds.append(ma)


them_ma(ma_sach, "BK-128")
assert ma_sach == ["BK-127", "BK-128"]
```

`ds` is a **local parameter**; `ma_sach` is at module level. Yet both **reference the same list**, so mutating through `ds` changes the data observable through `ma_sach`.

### 11.2. Rebinding a Parameter Does Not Rebind the Caller's Name

```python
ma_sach = ["BK-127"]


def gan_danh_sach_khac(ds: list[str]) -> None:
    ds = ["BK-999"]


gan_danh_sach_khac(ma_sach)
assert ma_sach == ["BK-127"]
```

`ds = ...` only rebinds the local name `ds` inside the function, leaving `ma_sach` at module level unchanged.

### 11.3. Mutating an Enclosing Object Does Not Require `nonlocal`

```python
def tao_bo_ghi():
    lich_su: list[str] = []

    def ghi(su_kien: str) -> None:
        lich_su.append(su_kien)

    def doc() -> list[str]:
        return list(lich_su)

    return ghi, doc


ghi, doc = tao_bo_ghi()
ghi("MƯỢN")
ghi("TRẢ")
assert doc() == ["MƯỢN", "TRẢ"]
```

`ghi` only **reads the name** `lich_su` from the enclosing scope and **mutates the list object**. It **does not rebind `lich_su`**, so `nonlocal` is not needed.

Conversely, writing `lich_su = lich_su + [su_kien]` inside `ghi` without `nonlocal` makes Python treat `lich_su` as local and raise `UnboundLocalError` when evaluating the right-hand side.

### 11.4. Be Careful When Returning Internal References Directly

```python
def tao_bo_ghi_khong_an_toan():
    lich_su = []

    def doc():
        return lich_su  # Returns the internal list directly.

    return doc


doc = tao_bo_ghi_khong_an_toan()
ds = doc()
ds.append("MODIFIED FROM OUTSIDE")
assert doc() == ["MODIFIED FROM OUTSIDE"]
```

If an API wants to protect invariants, it can return a **copy**, a **tuple**, or expose methods that validate modifications. "Hiding a name inside a closure" does not automatically turn mutable data immutable.

## 12. Default Parameters Also Have a Lifetime

In Python, a **parameter default-value expression** is evaluated when the `def` statement creates the function object, **not re-evaluated each time the function is called**.

### 12.1. Pitfall: A List as a Default

```python
def them_sach_sai(ma: str, ds: list[str] = []) -> list[str]:
    ds.append(ma)
    return ds


assert them_sach_sai("BK-127") == ["BK-127"]
assert them_sach_sai("BK-128") == ["BK-127", "BK-128"]
```

The second call **does not get a fresh empty list**. Both calls omitting `ds` share the default object created at function definition time.

This can become an **unintended shared-state source**. A function that appears independent per call ends up carrying data across calls.

### 12.2. Common Fix: Default to `None`

```python
def them_sach(
    ma: str,
    ds: list[str] | None = None,
) -> list[str]:
    if ds is None:
        ds = []
    ds.append(ma)
    return ds


a = them_sach("BK-127")
b = them_sach("BK-128")
assert a == ["BK-127"]
assert b == ["BK-128"]
assert a is not b
```

Whenever `ds` is omitted, the function body creates a separate list. If the caller **explicitly passes a list**, the function still mutates that list, as specified by the example contract.

### 12.3. Immutable Default Data Is Usually Safer

```python
def tinh_phi(so_ngay: int, muc_phi: int = 2000) -> int:
    return so_ngay * muc_phi


assert tinh_phi(3) == 6000
```

Here the default is an immutable integer, so there is no bug of a default list retaining items from earlier calls. However, if `muc_phi` is a **fee rate that changes over time**, hardcoding it as a function default can still cause business errors even without mutable aliasing.

### 12.4. When Default State Is Retained Intentionally

A function might intentionally use a mutable default as a cache or state store, yet that requires an explicit contract and concurrency control. In most learner-facing or request-handling APIs, this causes more surprise than benefit.

**Rule:** choose the lifecycle of state **explicitly**, instead of accidentally relying on when Python evaluates parameter defaults.

## 13. Name Lifetime vs. Object Lifetime

**Name scope** answers "where can I refer to this name?" **Object lifetime** answers "how long does the object continue to exist and remain retained by the system?"

The two questions are connected but do not have the same answer.

### 13.1. Returning an Object from a Function

```python
def tao_phieu() -> dict[str, str]:
    phieu = {
        "ma": "LN-101",
        "trang_thai": "OPEN",
    }
    return phieu


ket_qua = tao_phieu()
assert ket_qua["ma"] == "LN-101"
```

The local name `phieu` belonged to a completed function call, yet the `dict` object remains referenced by `ket_qua`. There is no reason for the data to vanish right after `return`.

### 13.2. Objects Can Live Through Containing Structures

```python
def tao_danh_muc() -> dict[str, list[str]]:
    sach = ["BK-127", "BK-128"]
    return {"ma_sach": sach}


danh_muc = tao_danh_muc()
assert danh_muc["ma_sach"] == ["BK-127", "BK-128"]
```

Reference path:

```text
danh_muc ──> dict
              |
              +-- "ma_sach" ──> list ["BK-127", "BK-128"]
```

The list remains accessible **indirectly via the dict**, even though the local name `sach` is no longer available from the call site.

### 13.3. Closures Retain Data in the Function Environment

```python
def tao_ham_doc():
    du_lieu = [10, 20, 30]

    def doc_tong():
        return sum(du_lieu)

    return doc_tong


ham_doc = tao_ham_doc()
assert ham_doc() == 60
```

`doc_tong` holds a reference path to `du_lieu` from its enclosing function. Even after `tao_ham_doc` finishes, the list can continue living because the closure still uses it.

### 13.4. An Existing Object Does Not Always Have an Accessible Name

In a complex program, an object may be held by:

- Containers like lists, dicts, sets, or attributes of another object.
- Closures or suspended coroutines.
- A task, callback, cache, or event subscription.
- Internal runtime or library structures.

An object can stay alive even with **no simple variable name** in the code currently being read. Conversely, the same name in a new function call can reference a completely different object.

## 14. `del`, Garbage Collection, and Unintended Memory Retention

### 14.1. `del` Is Not an "Immediate Object Destroy" Command

`del name` removes **the name binding** in the appropriate namespace; if the object still has other references, it does not lose usability.

```python
a = ["BK-127"]
b = a

del a
b.append("BK-128")

assert b == ["BK-127", "BK-128"]
```

The name `a` is no longer usable, yet the list still exists via `b`.

Similarly, `del ds[0]` **removes an element from a container**—it does not force the referenced object to be freed immediately. It may still be referenced elsewhere.

### 14.2. When Can Memory Be Reclaimed?

Python manages memory automatically. When an object **has no reachable reference path** from roots retained by the runtime, it becomes eligible for reclamation.

Some implementations such as CPython use **reference counting** alongside a cycle collector, so many objects are freed promptly when unreferenced. However, never write applications assuming:

> "After `del x`, memory and every resource must be freed immediately on the next line."

Exact collection timing is not a universal cross-implementation Python contract. Even when an object is reclaimed, the physical memory held by the process **is not necessarily returned immediately to the operating system**.

### 14.3. Reference Cycles

Two objects can reference each other:

```python
class Nut:
    def __init__(self, ten: str) -> None:
        self.ten = ten
        self.next: Nut | None = None


a = Nut("A")
b = Nut("B")
a.next = b
b.next = a
```

Structure:

```text
 a --> b
 ^     |
 +-----+
```

Even if names `a` and `b` are deleted elsewhere, the two objects still point to each other. The garbage collector handles many unreachable cycles; still, do not assume exact collection order or timing.

**Intentional cycles** can also appear in circular linked lists or graph structures. A cycle is not automatically a leak if it is no longer held by the active system, though it can make lifetime management more complex.

### 14.4. A Closure Can Retain Large Data

```python
def tao_bao_cao():
    du_lieu = [i for i in range(100_000)]

    def bao_cao() -> int:
        return len(du_lieu)

    return bao_cao


fn = tao_bao_cao()
assert fn() == 100_000
```

`fn` needs `du_lieu` and keeps a reference to the large list. If thousands of callbacks like this are stored in an event registry and never unregistered, memory can grow with the number of callbacks.

One design option is to keep **the precomputed count** instead of the whole list:

```python
def tao_bao_cao_gon():
    du_lieu = [i for i in range(100_000)]
    so_luong = len(du_lieu)

    def bao_cao() -> int:
        return so_luong

    return bao_cao
```

When the callback only needs the count, not retaining the large list reduces data kept alive. Yet if element details are needed later, that reduction **lacks sufficient information**. Optimizing lifetime must preserve the business specification.

### 14.5. Weak References

A **weak reference** lets you reference certain kinds of objects **without keeping them alive solely because of that weak reference**. Python provides the `weakref` module, often useful for caches or object registries.

Not every built-in type supports weak references identically; for example, a plain list cannot be weakly referenced directly like a basic Python class instance.

A weak reference **may stop returning the object** once the object is collected. Therefore, code using it must check the result rather than assuming the object is always alive.

Weak references do not replace ownership design: if an object must survive through a business operation, that operation must hold an appropriate strong reference throughout use.

## 15. Resource Lifetime Differs from Object Lifetime

A program can work with **operating system resources**:

- Open files.
- Sockets or network connections.
- Synchronization locks.
- Database transactions.
- External buffers, child processes, or devices.

The Python object representing a resource might still exist in memory, yet **the resource must be closed or released at the right time**. Waiting for the garbage collector can leave files/locks/connections open too long.

### 15.1. `with` Controls Resource Usage Lifetime

```python
from io import StringIO

with StringIO("BK-127\nBK-128\n") as stream:
    noi_dung = stream.read()
    assert stream.closed is False

assert noi_dung == "BK-127\nBK-128\n"
assert stream.closed is True
```

After leaving the `with` block, the `stream` object can still **be referenced by the same name** under Python scoping rules, yet the stream resource has been **closed** by the context manager.

This proves: **ending resource usage is not the same as ending name scope**.

### 15.2. Real Files and Exception Handling

```python
def doc_du_lieu(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
```

If reading succeeds, the function returns the contents. If reading fails, `with` still invokes context exit to close the opened file, per the context manager contract.

This is illustrative code and **does not read any file on its own** when appearing in documentation. Real applications also need path validation, access permissions, size limits, and I/O error handling.

### 15.3. `with` Blocks Do Not Create a Separate Local Scope

```python
from io import StringIO

with StringIO("A") as f:
    data = f.read()

assert data == "A"
assert f.closed
```

The names `f` and `data` remain present in their enclosing scope after the block. What changes is **the resource state** managed by the context manager, not Python creating a new local namespace for `with`.

### 15.4. `with` Does Not Have One Fixed Behavior for Every Object

A context manager may close a file, release a lock, log, commit a transaction, or restore configuration. You must read its contract.

For instance, in some database libraries, a context manager around a **connection** may **commit/rollback a transaction** without **automatically closing the connection**. Never infer from `with` syntax alone that every object gets closed.

### 15.5. Managing Locks and Transactions

A synchronization lock should be released even if work inside the protected region raises an exception. A transaction likewise needs rules to commit or roll back on failure.

These mechanisms concern **resource lifecycle**, not merely name scope. Bounding how long locks/transactions are held avoids deadlocks, unbounded resource retention, or exposing unintended intermediate state to other operations.

## 16. Generators, Callbacks, and Execution-Frame Lifetime

### 16.1. Generators Can Pause Instead of Terminating Completely

A function containing `yield` creates a generator: each iteration can resume execution from the suspended state.

```python
def day_so():
    tong = 0
    for x in (2, 3, 5):
        tong += x
        yield tong


g = day_so()
assert next(g) == 2
assert next(g) == 5
assert next(g) == 10
```

The local variable `tong` preserves its state across `next(g)` calls because **the generator's execution frame has not terminated** between yields.

### 16.2. Generators Can Hold Resources While Suspended

```python
da_don_dep: list[str] = []


def sinh_gia_tri():
    try:
        yield 1
        yield 2
    finally:
        da_don_dep.append("closed")


g = sinh_gia_tri()
assert next(g) == 1
g.close()
assert da_don_dep == ["closed"]
```

When `g.close()` is called after the generator has started, the generator executes cleanup and passes through `finally` in this example.

If a generator or iterator holds a file, connection, or lock while paused, ensure **timely closing** rather than hoping it gets garbage-collected.

### 16.3. Callbacks Retain Data Until Unregistered

Suppose a system stores callbacks to notify whenever a new book arrives. A callback may be a closure holding a user ID, configuration, or watchlist.

If the callback sits in a long-lived registry, objects referenced by the closure can also stay alive long-term. A sound design must specify:

- When are callbacks registered and unregistered?
- Does the callback hold sensitive data or large resources?
- What happens when a user logs out or a request ends?
- Are weak references or explicit unregistration mechanisms needed?

"The function was defined inside a request" does not guarantee it lives only for that request if a global registry retains the function.

## 17. Call Stack, Frames, Heap, and Scope: Do Not Equate Them

When a function is called, the runtime must store information such as parameters, continuation point, and local bindings. We typically call such an execution unit a **call frame**.

```text
main()
  └─ xu_ly_request()
       └─ tinh_phi()
            └─ kiem_tra_dieu_kien()
```

The **call stack** model helps understand the active call chain: a caller can wait for a callee to return. However, **do not assume every object referenced by a local variable is allocated directly on the call stack**.

### 17.1. Execution Frames and Objects

```python
def tao_mang(n: int) -> list[int]:
    ket_qua = [0] * n
    return ket_qua


a = tao_mang(4)
assert a == [0, 0, 0, 0]
```

The name `ket_qua` is local to one call. The returned list object can continue to exist regardless of the ordinary call frame having finished.

In common Python implementations, many objects are runtime-managed in dynamically allocated memory; however, exact physical layout of call frames, optimizations, and heaps is an **implementation detail**, not a simple source-level scope rule.

### 17.2. Closures Make State Outlive a Call

```text
tao_bo_dem():
  creates so_lan = 0
  creates function tang referencing so_lan
  return tang

After tao_bo_dem finishes:
  local variable is no longer part of an active call
  yet closure tang still has access to the required binding
```

Trying to explain closures with "every local variable always dies when a function returns" contradicts observed behavior. Separate **call lifetime**, **lifetime of bindings captured by a closure**, and **object lifetime**.

### 17.3. Recursion and Identically Spelled Local Names

```python
def giai_thua(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    if n <= 1:
        return 1
    ket_qua_con = giai_thua(n - 1)
    return n * ket_qua_con


assert giai_thua(4) == 24
```

The calls `giai_thua(4)`, `giai_thua(3)`, `giai_thua(2)`, ... all share the parameter name `n` yet have **separate local bindings**.

Recursion depth can increase memory used by active call frames and hit environment limits. Identical local names **do not mean calls share one single `n` variable**.

### 17.4. "Stack and Heap" in Other Languages

In C or C++, local variables with **automatic storage duration** typically end when the corresponding execution scope exits; dynamically allocated objects have different management mechanisms. Returning a pointer to an automatic local variable can produce a **dangling pointer**.

In Rust, the **ownership and borrowing** system enforces rules preventing references from outliving the data they point to. Yet name scope, reference lifetime, and actual object lifetime remain distinct concepts to separate.

**Never assume Python, C, and Rust share the same memory-freeing mechanism just because they all write local variables inside a function.**

## 18. State per Request, Thread, and Asynchronous Task

A web server can process multiple requests overlapping in time. If current-request details are stored in a global variable, two requests can **overwrite each other's state**.

### 18.1. Example Failure Model from Using a Global

Suppose:

```python
request_id_hien_tai = None


def bat_dau_request(request_id: str) -> None:
    global request_id_hien_tai
    request_id_hien_tai = request_id
```

In a simple sequential program, this may work as expected. Yet if request A sets `request_id_hien_tai="A"` and pauses, and request B sets it to `"B"`, when A resumes it can mistakenly read `"B"`.

A shared global variable **is not** an isolated per-request state store.

### 18.2. Clearer Alternative: Pass Context Explicitly

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    user_id: str


def tao_log(ctx: RequestContext, message: str) -> str:
    return f"[{ctx.request_id}][{ctx.user_id}] {message}"


ctx_a = RequestContext("REQ-A", "U-01")
ctx_b = RequestContext("REQ-B", "U-02")

assert tao_log(ctx_a, "started") == "[REQ-A][U-01] started"
assert tao_log(ctx_b, "started") == "[REQ-B][U-02] started"
```

Each call receives its specific context, eliminating guesswork about "the current request" from a shared variable. This benefits testing, logging, and authorization checks.

### 18.3. `threading.local` and `contextvars`

Python has mechanisms for storing data per **execution context**:

- `threading.local`: attributes attached separately per **thread** under the module's mechanism.
- `contextvars.ContextVar`: supports **context**-scoped values, suited for many task-based asynchronous applications.

`ContextVar` example:

```python
from contextvars import ContextVar

request_id: ContextVar[str | None] = ContextVar(
    "request_id",
    default=None,
)


def xu_ly_mot_request(ma: str) -> str:
    token = request_id.set(ma)
    try:
        hien_tai = request_id.get()
        assert hien_tai is not None
        return hien_tai
    finally:
        request_id.reset(token)


assert xu_ly_mot_request("REQ-A") == "REQ-A"
assert request_id.get() is None
```

`reset(token)` restores the value prior to `set` in the corresponding context, even if the body raises an exception.

**Caution:** `ContextVar` does not automatically make objects safe when multiple tasks mutate **the same mutable list/dict**. It isolates bindings **per context**, yet if multiple contexts hold the same mutable object, sharing can still cause bugs.

### 18.4. Context and Lifetime When Spawning Tasks

In `asyncio`, tasks can hold state across many `await` points. A local name in a coroutine stays alive while the coroutine is suspended. Task creation and context copying follow specific rules, so consider:

- When is the task created, executed, and finished?
- Does the task retain references to large objects or connections?
- When the task is cancelled, does cleanup logic run?
- Has the request already ended while a background task still uses request data?

Do not just run `del local_name` and assume request data or resources inside a task are cleaned up.

### 18.5. Under Concurrency, Narrow Scope Helps but Does Not Solve Everything

Passing an immutable `RequestContext` helps prevent using the wrong user's data, yet if two requests update **the last single copy of a book**, transactions or synchronization are still needed to avoid double-lending.

**Name scope** reduces implicit dependencies; **system invariants** and **concurrency coordination** protect correctness when shared state is mutated.

## 19. Applications in Operating Systems, Networking, and Databases

### 19.1. Operating Systems: Lifetimes of Out-of-Memory Resources

A local name `file` can reference a file-management object; an open file also involves an OS-managed **file descriptor** or handle.

If code leaves too many files open, the program can hit handle limits even though many local variables have left scope. Resource-management APIs should therefore **close files explicitly**, typically via context managers.

Similarly, holding a lock too long blocks other threads; returning a lock-holding object without a clear release policy can cause deadlocks or resource starvation.

### 19.2. Networking: Request Lifetime Differs from Application Lifetime

A web process can stay alive for hours while individual requests last briefly. Module variables or shared caches have lifetimes **closer to the process**, not the request.

For example, writing `current_user` into a global lets later requests see an earlier request's identity. Beyond correctness, this risks **cross-user data leakage**.

A good design usually:

- Passes authenticated user info explicitly into the calls that need it.
- Uses shared caches only for data permitted to be shared.
- Avoids holding large request objects directly in long-lived callbacks unnecessarily.
- Cleans up connections and callbacks when the request lifecycle ends.

### 19.3. Databases: Transactions Are Not Local Variables

Suppose:

```python
def xu_ly_muon_sach(repository, user_id: str, copy_id: str):
    phieu = repository.tao_phieu(user_id, copy_id)
    return phieu
```

The local name `phieu` tells nothing about whether:

- The transaction has **committed**.
- The connection was **closed** or returned to the pool.
- The constraint "a copy has at most one open loan" was protected.
- The loan was durably persisted or is merely an in-memory object.

Those belong to **transaction and authoritative-data lifecycles**, managed via repository/transaction APIs and database mechanisms.

### 19.4. Caches and Callbacks: Local Names Can Retain Resources Long-Term

A global cache may reference objects containing sockets, user data, or callback closures. Once the creating function finishes, the cache still keeps them alive.

Therefore a system must specify:

- Does the cache have a size cap and TTL?
- Are references to personal data evicted upon retention expiry?
- Can callbacks form reference cycles or hold large objects?
- Which resources must be cleaned up **before** objects lose reference paths?

Lifetime design is not only about saving RAM—it also affects **security, consistency, and resilience**.

## 20. Verifying Scope and Lifetime with Tests

When testing scope-related code, do not inspect only the return value. Observe **which names were bound, which objects were mutated, which side effects remain after the function exits, and which resources were closed**.

### 20.1. Testing Independence Across Calls

```python
def tao_gio_hang() -> list[str]:
    return []


gio_a = tao_gio_hang()
gio_b = tao_gio_hang()

gio_a.append("BK-127")
assert gio_a == ["BK-127"]
assert gio_b == []
assert gio_a is not gio_b
```

This test catches the bug where two carts accidentally share one list.

### 20.2. Testing Independent State Across Two Closures

```python
def tao_counter():
    count = 0

    def inc():
        nonlocal count
        count += 1
        return count

    return inc


a = tao_counter()
b = tao_counter()
assert a() == 1
assert a() == 2
assert b() == 1
```

If `a()` and `b()` interfere with each other, the design may accidentally be using module state or a shared mutable default.

### 20.3. Testing Resource Cleanup After Errors

```python
from contextlib import contextmanager

su_kien: list[str] = []


@contextmanager
def tai_nguyen_minh_hoa():
    su_kien.append("open")
    try:
        yield "resource"
    finally:
        su_kien.append("close")


try:
    with tai_nguyen_minh_hoa() as resource:
        assert resource == "resource"
        raise RuntimeError("Simulated error")
except RuntimeError:
    pass

assert su_kien == ["open", "close"]
```

This example does not open an actual OS resource; it simulates the **open–use–cleanup** contract. The test verifies the `finally` branch executes in the tested error scenario, without proving by itself that every real context manager cleans up all resource types successfully.

### 20.4. Measuring Memory Requires Clear Scenarios and Limits

If you suspect a callback retains large objects, check:

1. Number of registered callbacks before/after each request.
2. Whether unregistration runs when a request/session ends.
3. Which caches or containers still hold strong references.
4. Whether resource lifecycles like sockets/files remain open.

Do not conclude "memory leak" just because process RSS does not drop right after `del`. Allocators may retain memory pools for reuse even after objects are freed. Separate **retained objects** from **allocator-held memory**.

### 20.5. Combine Testing with Design Invariants

A useful request invariant:

> "All user data is bound strictly to the request's context and is never accessed from another request unless explicitly authorized sharing applies."

A resource invariant:

> "Every successful acquisition of a resource owned by an operation has a matching completion or cleanup path, including exception paths."

Tests can find **concrete counterexamples**; invariant reasoning explains why the architecture rules out invalid states.

## 21. Looking at Other Languages to Avoid Misunderstandings

The term `scope` appears across languages with differing rules.

| Concept | Python | Modern JavaScript | C/C++ (typical model) |
| --- | --- | --- | --- |
| Function scope | Functions create local scope. | Functions create scope; `let`/`const` also have block scope. | Block/function scopes depend on syntax and declaration kind. |
| Do `if`/`for` create block scope for ordinary names? | No, for normal assignments in a function. | `let`/`const` are block-scoped; `var` follows different rules. | `{...}` blocks typically create block scope. |
| Closures | Yes; free variables retained under nested-function semantics. | Yes; functions capture lexical environment. | Not a standard nested-function feature in C; C++ has lambda captures with multiple modes. |
| Object memory management | Automatic via runtime; collection timing should not be assumed. | Typically automatic via runtime. | Multiple storage durations and explicit management; misuse can cause dangling pointers. |
| External resources | `with`/context managers common. | Resource management APIs vary by environment. | RAII in C++ ties resource lifecycle to objects; C typically needs explicit close calls. |

### 21.1. JavaScript: `let` and Block Scope

```javascript
let x = 10;

if (true) {
  let x = 20;
  console.log(x); // 20
}

console.log(x); // 10
```

`let x` inside the block is block-scoped and shadows the outer `x`. This is an important difference from Python `if` examples, where normal name assignment creates no new block scope.

JavaScript also has the **temporal dead zone** for `let`/`const` before initialization within the relevant scope, so not every JavaScript "read before assignment" error can be treated identically to Python's `UnboundLocalError`.

### 21.2. Python Does Not Treat Every Name Declaration Identically

In Python, `def` and `class` also bind names while constructing **function/class objects** with specific semantics. `import` binds names to modules or module attributes. Comprehensions, exception handlers, and assignment expressions have detailed syntactic rules.

**The core lesson is not memorizing a single table for all languages**, but knowing to ask:

1. Which scope does this name belong to?
2. Is that scope determined lexically or by runtime context?
3. Does rebinding the name alter a shared binding?
4. Do any objects or resources remain alive after leaving the block or function?

## 22. Common Misconceptions and Pitfalls

| Misconception or error | What actually happens | How to prevent |
| --- | --- | --- |
| "A local name matching a global automatically updates the global." | Assigning in a function usually creates a local shadowing the global. | Pass state via parameters/return values or declare scope explicitly. |
| "If a global exists, an unassigned local falls back to the global." | A local name can raise `UnboundLocalError` if read before assignment. | Guarantee initialization on all paths; avoid ad-hoc global fallbacks. |
| "A `for` loop creates a fresh local scope on each iteration." | Regular Python `for` loops create no new function/block scope. | Watch loop variables in closures and zero-iteration cases. |
| "Lambdas in a loop remember each iteration's `i`." | Closures may read **one shared `i` binding** after the loop ends. | Use default parameters or a factory function creating separate bindings. |
| "Mutating an enclosing list requires `nonlocal`." | `append` mutates the object; it does not rebind the name, so `nonlocal` is unnecessary. | Distinguish mutation from rebinding. |
| "Assigning `b = a` copies the list." | Both names can reference the same list. | Copy explicitly when independence is needed. |
| "Returning an internal list from a closure keeps data private." | Callers can mutate the list if given direct reference. | Return a copy/tuple or provide a controlled mutation API. |
| "`def f(items=[])` creates a new list each call." | Mutable defaults are typically evaluated once at definition time and shared across calls. | Use `None` and create a fresh list in the body. |
| "`del x` destroys the object immediately." | It removes a name binding; the object can still have other references. | Trace reference paths; do not rely on collection timing. |
| "When a function ends, locally created objects must vanish." | Objects may be returned or kept in containers, closures, or callbacks. | Identify who holds references and the intended lifecycle. |
| "A reference cycle always leaks memory." | Runtimes can collect unreachable cycles; conversely, caches can keep cycles alive. | Inspect reachability from live roots; do not judge solely by cycle shape. |
| "Leaving `with` ends the variable's scope." | `with` creates no new local scope; the context manager handles resource lifecycle. | Separate resource state from name resolution. |
| "Every `with` closes a connection." | Behavior depends on the context manager; some only manage transactions. | Read open/close, commit/rollback contracts and test error paths. |
| "`ContextVar` makes every stored object thread/task-safe." | Context separates bindings per context, not shared mutable objects. | Use immutable data or synchronization when sharing objects. |
| "A global `current_user` is convenient for web requests." | Concurrent requests can overwrite it, leaking identity or permissions. | Pass request context or use lifecycle-scoped context mechanisms. |
| "Because `file` is local to a function, the file descriptor closes on return." | Resource lifetime depends on explicit closing or proper context managers. | Use context managers or explicit close APIs. |
| "A bare name in a method reads the class attribute." | Bare names in methods do not look up the class namespace automatically. | Use `self.attr` or an appropriate class reference. |
| "Running `del` must drop process RAM immediately." | Allocators may retain memory regions for reuse. | Measure object retention and memory by scenario before concluding. |

## 23. Practice Exercises and Guided Solutions

### Exercise 1 — Local Shadowing Global

Predict the result:

```python
value = 10


def f():
    value = 20
    return value


result = f()
```

**Answer:** `result == 20` and `value == 10` at module level. `value` inside the function is local; the assignment does not change the global.

### Exercise 2 — Reading Before Assignment

What happens below?

```python
count = 5


def add_one():
    count += 1
    return count
```

**Answer:** calling `add_one()` raises `UnboundLocalError`. The augmented assignment makes `count` local; before incrementing, the local name has no value.

**Improvement:** if the input is a count, write:

```python
def add_one(current: int) -> int:
    return current + 1


assert add_one(5) == 6
```

If updating a global is genuinely required, `global count` can be used, but weigh shared state and testability.

### Exercise 3 — Shadowed Built-in Name

Given:

```python
def f(items: list[int]) -> int:
    len = 100
    return len(items)
```

Does the function return the element count?

**Answer:** no. The local name `len` is bound to integer 100, so `len(items)` tries to call an integer, raising `TypeError`.

Fix by choosing another local name, e.g., `expected_length`, letting the function use built-in `len` as intended.

### Exercise 4 — `nonlocal` vs. `global`

Predict the values:

```python
x = 1


def outer():
    x = 2

    def inner():
        nonlocal x
        x += 10

    inner()
    return x


y = outer()
```

**Answer:** `y == 12` and `x == 1` at module level. `nonlocal` modifies `outer`'s `x` binding, not the global.

### Exercise 5 — Closures Created in a Loop

Given:

```python
def build():
    result = []
    for i in range(4):
        result.append(lambda: i * 2)
    return result


funcs = build()
values = [f() for f in funcs]
```

**Answer:** `values == [6, 6, 6, 6]`, because every closure references the single `i` binding whose final value is 3.

To get `[0,2,4,6]`:

```python
def build_fixed():
    return [lambda i=i: i * 2 for i in range(4)]


assert [f() for f in build_fixed()] == [0, 2, 4, 6]
```

### Exercise 6 — Returned Object Remains Alive

Given:

```python
def create():
    items = ["A", "B"]
    return items


x = create()
```

Explain why `x[0]` is still valid after `create` returns.

**Answer:** `items` is a local name; the list object is returned and bound to `x` at the caller. Object lifetime does not depend on whether `items` can still be looked up directly.

### Exercise 7 — Two Names for One List

Predict:

```python
data = [1]


def change(x: list[int]) -> None:
    x.append(2)
    x = [3]


change(data)
```

**Answer:** `data == [1,2]`. `append` mutates the list shared between local parameter `x` and `data`. The subsequent `x = [3]` only rebinds the local parameter, leaving `data` unchanged.

### Exercise 8 — Mutable Default

Given:

```python
def push(x, xs=[]):
    xs.append(x)
    return xs


a = push(1)
b = push(2)
```

Predict `a`, `b`, and their identities.

**Answer:** `a == [1,2]`, `b == [1,2]`, and `a is b` is True, because both calls share the same default list. The first result `a` also changes after the second call.

Fix with `xs=None` and create a fresh list whenever no argument is passed.

### Exercise 9 — Loops and Unassigned Variables

```python
def last(a: list[int]) -> int:
    for item in a:
        result = item
    return result
```

What if `a=[]`?

**Answer:** the `for` loop does not run, `result` is never assigned in the call, so reading it raises `UnboundLocalError`. Define a contract for empty sequences: return `None`, raise a specific exception, or use a valid default.

### Exercise 10 — Comprehensions and Loop Variables

```python
i = 99
result = [i for i in range(3)]
```

**Answer:** `result == [0,1,2]` and `i == 99`. The loop variable of a Python 3 list comprehension does not alter `i` in the outer scope.

### Exercise 11 — Name Scope Inside a Class

```python
label = "global"


class Example:
    label = "class"

    def get_label(self):
        return label


result = Example().get_label()
```

**Answer:** `result == "global"`. A bare name inside a method resolves according to function scope semantics, not automatically referencing `Example.label`. Change to `return self.label` to read the corresponding attribute.

### Exercise 12 — Deleting a Name While Keeping the Object

```python
a = ["X"]
b = a
del a
b.append("Y")
```

**Answer:** `b == ["X","Y"]`. `del a` deletes the name binding `a`, without destroying the list since `b` still holds a reference.

### Exercise 13 — Does the Name Still Exist After `with`?

```python
from io import StringIO

with StringIO("hello") as f:
    text = f.read()

status = f.closed
```

**Answer:** `text == "hello"`, `status is True`. The name `f` is still resolvable in the enclosing scope; **the stream object is closed** by the context manager. This illustrates resource lifetime differing from name scope.

### Exercise 14 — Requests A and B Sharing One Global Variable

Two web requests interleave as:

```text
A: current_user = "U-A"
A: pauses waiting for I/O
B: current_user = "U-B"
A: reads current_user
```

Which value can request A receive?

**Answer:** if sharing one global name under this interleaving, A can read `"U-B"`. This is **wrong-request data** and can cause authorization flaws. Avoid this by passing context per request or using appropriate context mechanisms; permissions must be verified by authoritative components.

### Exercise 15 — Closure Retaining Memory

A function builds a list of one million records, then returns a callback returning only `len(list)`. The callback is stored in a global registry. Even after the creator function finishes, why can the list stay alive?

**Solution hint:** the callback closure can retain a reference to the list; the registry retains the callback; thus a reference path exists from a long-lived component to the list. If only the count is needed, precomputing `count=len(list)` and letting the callback capture `count` saves memory, provided the contract does not require future updates.

### Exercise 16 — Cleaning Up Resources on Exceptions

A program opens a file and processes 100 records. At record 20, the handler raises an exception. Propose how to guarantee the file closes.

**Solution hint:** use a context manager `with open(...) as f:` so context exit handles closing the file even when an exception occurs inside the block. For other resource libraries, confirm whether the specific context manager actually closes the resource or only manages transactions.

### Exercise 17 — Recursion and Local Variables

`giai_thua(4)` calls `giai_thua(3)` and `giai_thua(2)`. Do the `n` parameter variables share one binding?

**Answer:** no. Each call has its own local bindings; `n` values differ across calls. Having the same name does not make frames share one local variable. Deep recursion incurs execution-frame cost and environment limits.

### Exercise 18 — Returning an Internal List Through an API

A closure holds list `items` and returns it directly:

```python
def make_store():
    items = []

    def read():
        return items

    def write(x):
        items.append(x)

    return read, write
```

Why can API callers mutate data without calling `write`?

**Answer:** `read()` returns the internal list itself. A caller can run `read().append(...)`. To control mutations, return a copy/tuple or an appropriate read-only interface depending on requirements.

### Exercise 19 — Generator Lifetime

```python
def gen():
    x = [1, 2, 3]
    yield len(x)
    yield x[0]


g = gen()
first = next(g)
```

Is `x` still needed while the generator is paused after the first `next(g)`?

**Answer:** yes. The generator will continue using `x[0]` when `next` is called again, so related state is retained across yields. Do not treat a single `yield` as a completed function call.

### Exercise 20 — Comparing Lifetimes and Scope

Fill in "name scope", "object lifetime", or "resource usage lifetime" for each question:

1. Where in the program can `x` be written?
2. How long is a returned list still referenced by another variable?
3. Should a socket close at request end or timeout?
4. Which function level's binding does `nonlocal` change?
5. How long does a cached callback keep large data alive?

**Answer:** (1) name scope; (2) object lifetime; (3) resource usage lifetime; (4) name scope and binding; (5) object lifetime via reference paths.

## 24. Checklist Before Accepting a Stateful Design

| Question | Clear design criterion |
| --- | --- |
| Where is the name looked up? | Know whether local, enclosing, module, or builtin; do not assume "nearest on call stack." |
| Is the name shadowed? | Avoid colliding with globals, parameters, or builtins. |
| Can a local be read before assignment? | All read paths initialize it or explicitly fail. |
| Are `global`/`nonlocal` used? | Know the exact binding updated and why it is needed. |
| Do closures read variables later at runtime? | Do not confuse late binding with copying at creation time. |
| Is state isolated per call? | Avoid unintended shared mutable defaults. |
| Do multiple names reference one object? | Distinguish rebinding and mutation; check aliases and shallow copies. |
| Does the API expose internal mutables? | Return copies/immutables or define mutation rights explicitly. |
| What can keep objects alive long-term? | Inspect containers, callbacks, closures, generators, caches, and tasks. |
| Is `del` used to close resources? | Never; manage resource lifecycles with dedicated contracts. |
| Is there an open–close lifecycle for files/sockets/locks/transactions? | Cleanup paths exist on both success and failure. |
| Is there concurrent or async execution? | Per-request/context state and shared data have safe mechanisms. |
| Is sensitive data retained too long? | Keep only as long as needed; clear registrations/caches per policy. |
| Can it be tested independently? | Minimal mutable global dependencies; tests for aliasing, scope, and lifecycle. |
| Are memory conclusions backed by evidence? | Separate object retention, GC, and allocator-retained memory. |

## 25. Summary

Name scope, name shadowing, and data lifetime are foundational for explaining **what a program is actually reading or modifying**, far beyond variable-naming conventions.

- **Scope** determines where a name is resolved. In Python functions, the **LEGB** rule identifies local, enclosing, global, and built-in names.
- **Shadowing** occurs when a name in a closer scope hides an identically spelled name in an outer scope. Assigning a local does not automatically change a global; an unassigned local can raise `UnboundLocalError`.
- **`global` and `nonlocal`** specify which scope's name is rebound. They do not manage concurrency or protect data on their own.
- **Closures** retain bindings from enclosing functions and survive after the outer function returns. Closures built in loops easily hit **late binding** when sharing one loop variable.
- **Names and objects are distinct.** Rebinding a name does not necessarily mutate an object; two names can point to one mutable list; mutable default parameters can be shared across calls.
- **Object lifetime** can extend past function calls via references from containers, closures, tasks, callbacks, or caches. `del` removes a binding rather than guaranteeing immediate object destruction.
- **OS resources** have their own lifecycles: close files, release locks, finish transactions, and handle sockets by contract—usually via context managers—instead of waiting for garbage collection.
- **State in multi-request/multithreaded systems** requires clear ownership and context. Narrow scope clarifies dependencies, while synchronization and transactions protect invariants under concurrent updates.

When a program reads the wrong data or retains memory too long, trace four questions: **"In which scope is this name resolved? Which object does it reference? Who else still holds that object? And when must associated resources be released?"** Answering accurately prevents subtle bugs, from a lambda in a loop to callback leaks, cross-request user mix-ups, or unclosed transactions.
