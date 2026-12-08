# Type Errors

In a Domain-Specific Language (DSL), the type system defines what kinds of values exist, how they combine, and which operations are permitted. A **type error** occurs when an expression, assignment, function call, or program construct uses a value in a way incompatible with the type required by the language.

For example, if `tong_tien` has type `Money` and `ngay_giao` has type `Date`, the expression `tong_tien + ngay_giao` is normally invalid. Both values can be stored as data in a computer, yet they represent different concepts and have no natural addition in the domain. The type system catches this error before the program produces wrong results.

Type errors can be detected at compile time, during model validation, or at runtime depending on DSL design. A good error message must clearly identify the location, actual type, expected type, and applicable fixes. In domain DSLs, type checking must also account for units of measure, currency, status, identifiers, and data types carrying business meaning.

## 1. What Is a Type Error?

A data type describes the set of values an expression can produce together with valid operations on those values. A type error occurs when a program violates this contract.

Example:

```text
so_luong: Integer = 5
don_gia: Money = 100000 VND

thanh_tien = so_luong * don_gia       # valid if the DSL defines this multiplication
ngay_giao = 2026-11-20
ket_qua = don_gia + ngay_giao         # type error
```

On the last line, the `+` operator takes a monetary value and a date value. If the DSL does not define addition between `Money` and `Date`, the expression has no valid type meaning.

A type error is not necessarily a syntax error. The parser may recognize the `a + b` structure completely accurately, while the type-checking phase discovers that the two operands are incompatible.

### 1.1. Type and Value

A value is concrete data, whereas a type describes the kind of that data. For instance, `42` is a value that can belong to type `Integer`; `"DH102"` is a value that can belong to type `String`; `650000 VND` is a value belonging to type `Money`.

Types do not just determine storage representation. They also define meaning and permitted operations. `OrderId` and `CustomerId` may both be stored as strings, yet mistakenly using a customer ID where an order ID is required can be a type error if the DSL separates those two identifier types.

### 1.2. The Type System as the Language Contract

A type system is the set of rules determining how types are assigned to expressions and how programs are checked. A type system can specify:

- Which types can be declared and used.
- Which operand types operators accept.
- Which parameter types functions accept and what types they return.
- Which values can be assigned to variables or properties.
- Which types can be converted or substituted for other types.
- How missing, null, or unknown values are handled.
- When errors are detected and how they are reported.

A clear type system helps DSL authors predict which programs are valid and prevents the runtime from having to guess data meanings.

## 2. Common Situations Causing Type Errors

Type errors can appear across many DSL constructs, not only in arithmetic operations.

### 2.1. Incompatible Operands

Operators have their own type contracts. For instance, numeric addition typically takes two numeric operands; date comparison takes two compatible date or instant values.

```text
so_luong + 3              # valid if so_luong is a suitable numeric type
ngay_tao < ngay_ket_thuc  # valid if both values have compatible time types
so_luong + ngay_tao       # type error
```

### 2.2. Assigning a Value of the Wrong Type

The value on the right-hand side of an assignment must be compatible with the type of the variable or property on the left-hand side.

```text
so_luong: Integer
so_luong = 12             # valid
so_luong = "mười hai"     # type error
```

### 2.3. Passing Arguments of the Wrong Type

When calling a function, each argument must match the corresponding parameter type.

```text
tinh_phi(khoang_cach: Distance, don_gia: MoneyPerDistance)

tinh_phi(8 km, 5000 VND/km)    # valid
tinh_phi("8 km", 5000)        # may have type errors on both arguments
```

### 2.4. Returning the Wrong Type

If a function is declared to return `Money`, every normal return path must produce a value compatible with `Money`.

```text
function tinh_tien() -> Money {
    return 30000 VND
}
```

If one branch returns a message string instead of currency, the type system must report an error or require the function to use a general result type such as `Result<Money, Error>`.

### 2.5. Accessing a Nonexistent or Mis-Typed Property

An expression `don_hang.tong_tien` is valid only if the type of `don_hang` has property `tong_tien` and access permissions allow using that property. If the property name does not exist, that is usually a name resolution or member access error; if the property exists yet its type does not fit the subsequent operation, that is a type error.

### 2.6. Conditional Branches Returning Inconsistent Types

If a conditional expression produces a value in both branches, the two branches need compatible result types.

```text
ket_qua = if da_thanh_toan then 100000 VND else "chưa thanh toán"
```

The expression above mixes `Money` and `String`. The DSL may reject it, or require declaring an explicit common result type such as `PaymentStatus` or `Result<Money, String>`.

### 2.7. Incompatible Collection Element Types

A list declared as `List<Money>` should not accept a `Date` element.

```text
phi_phat_sinh: List<Money> = [10000 VND, 20000 VND]
phi_phat_sinh.add(2026-11-20)   # type error
```

### 2.8. Using the Wrong Unit or Domain Type

Quantities can both be represented by numbers yet not be arbitrarily interchangeable.

```text
khoi_luong: Weight = 5 kg
khoang_cach: Distance = 5 km
ket_qua = khoi_luong + khoang_cach  # type error
```

This case is especially important in engineering, financial, logistics, scientific, and system-configuration DSLs.

## 3. Static Type Errors and Dynamic Type Errors

When an error is detected depends on the DSL's typing model.

### 3.1. Static Type Checking

In static typing, the compiler or validator determines expression types before the program is executed. If the program contains an invalid operation, the checking phase reports an error.

Example:

```text
gia_tri: Money = 50000 VND
ngay: Date = 2026-11-20

ket_qua = gia_tri + ngay   # detected before execution
```

The advantage of static checking is that errors can be caught early, messages can be tied to source code, and the runtime needs fewer type-error checks. In return, the type system and checker can become complex, especially when the DSL supports generics, type inference, or plugins.

### 3.2. Dynamic Type Checking

In dynamic typing, the actual type of a value is checked at runtime. An expression may be accepted during parsing yet raise an error when input data does not match.

For example, a field `gia_tri` read from external data may contain a number in one record and a string in another. When the runtime executes `gia_tri + 10`, the outcome depends on the actual runtime type.

The advantage is flexibility when data is not fixed or the DSL processes varying content. The drawback is that some errors surface only when the program runs on specific data, requiring strong testing and runtime error handling.

### 3.3. Hybrid Type Systems

A DSL can combine static and dynamic checking. The compiler checks what can be determined from the program; the runtime checks what depends on live data.

For instance, the compiler verifies `tong_tien` is declared as `Money`, while the runtime still checks whether data loaded from a service has a valid format and currency code.

### 3.4. Comparison

| Criterion | Static Typing | Dynamic Typing | Hybrid Typing |
|---|---|---|---|
| Checking time | Before execution | During execution | Both |
| Errors caught early | Many structural type errors | Fewer if live data is absent | Errors inferable from the program |
| Data flexibility | Usually stricter | Usually more flexible | Depends on checked region |
| Runtime cost | Can be lower | May need frequent checks | Depends on dynamic portion |
| Info needed by compiler | Declared types and typing rules | May be less | Partly static and partly runtime |

No single choice fits every DSL. Infrastructure configuration or financial policy DSLs usually benefit from static checking; flexible data-processing DSLs may need additional dynamic checking.

## 4. Typing Judgments and Inference Rules

To describe a type system formally, **typing judgments** can be used. A common notation is:

```text
Gamma |- e : T
```

Read as: in typing environment `Gamma`, expression `e` has type `T`.

`Gamma` holds type information for variables, functions, properties, and usable names. The `|-` symbol denotes derivability or proving a judgment.

### 4.1. Rule for Literals

An integer literal can be assigned type `Integer`:

```text
---------------------- (T-Integer)
Gamma |- 42 : Integer
```

A Boolean literal has type `Boolean`:

```text
-------------------------- (T-Boolean)
Gamma |- true : Boolean
```

A currency literal can carry type `Money` with unit information:

```text
------------------------------------- (T-Money)
Gamma |- 50000 VND : Money<VND>
```

### 4.2. Rule for Variables

If the typing environment records `x : T`, we can derive:

```text
x : T in Gamma
------------------ (T-Variable)
Gamma |- x : T
```

If a name is undeclared, this is first a name resolution error. Do not assign it an arbitrary type just to continue checking.

### 4.3. Rule for Addition

For integer addition:

```text
Gamma |- e1 : Integer     Gamma |- e2 : Integer
------------------------------------------------ (T-Add)
Gamma |- e1 + e2 : Integer
```

The rule permits addition only when both operands have type `Integer`. A DSL can add rules for `Decimal`, `Money`, or other domain types, though each case must be defined individually.

### 4.4. Rule for Conditionals

For an `if` expression, the condition must have type Boolean:

```text
Gamma |- condition : Boolean
Gamma |- thenExpr : T
Gamma |- elseExpr : T
--------------------------------------- (T-If)
Gamma |- if condition then thenExpr else elseExpr : T
```

The rule above requires both branches to share the same type `T`. A more advanced type system may allow a common type `U` if both branches can widen to `U` under subtyping or type join rules.

### 4.5. Rule for Function Calls

If function `f` has type `(T1, T2) -> R`, the first argument requires type `T1`, the second argument requires type `T2`, and the result has type `R`.

```text
Gamma |- e1 : T1     Gamma |- e2 : T2
f : (T1, T2) -> R in Gamma
--------------------------------------- (T-Call)
Gamma |- f(e1, e2) : R
```

If the number or types of arguments do not match, the compiler reports an error at the function call and identifies the corresponding parameter.

## 5. Type Errors in Expressions and Operators

Each operator has a contract for operand types and result types. When an expression violates that contract, the type system must indicate the location and cause.

### 5.1. Arithmetic Operations

Some examples:

```text
3 + 4                    # Integer + Integer
2.5 * 4                  # Decimal * Integer, if a conversion rule exists
10000 VND + 5000 VND     # Money with the same currency code
10000 VND + 5000 USD     # error if no currency conversion rule exists
"10" - 2                 # error if String does not auto-convert to Number
```

Valid operations should not be inferred from storage representation. A string containing digits is not automatically a number; two monetary amounts with different currency codes cannot automatically be added.

### 5.2. Comparison Operations

Comparison operators require two operands with a comparable relationship.

```text
ngay_tao < ngay_giao            # Date with Date
tong_tien >= 500000 VND         # Money with Money<VND>
trang_thai > DA_GIAO            # may error if enum has no ordering
ma_don < ngay_tao                # type error
```

With domain types, equality comparison and ordering comparison can have different rules. An enum type may support `==` without supporting `<` or `>`.

### 5.3. Logical Operations

The operators `AND`, `OR`, and `NOT` typically require Boolean:

```text
da_thanh_toan AND co_hang       # Boolean AND Boolean
NOT da_huy                      # NOT Boolean
da_thanh_toan AND tong_tien     # error if tong_tien is Money
```

If the DSL uses three-valued logic with `true`, `false`, and `unknown`, a separate logical type or an extended rule for nullable Boolean is needed. Do not silently treat `Money` or strings as truthy unless the specification explicitly states so.

### 5.4. String Concatenation

If `+` is used for string concatenation, define the types clearly:

```text
"DH" + "102"       # String + String
"DH" + 102          # valid only if an explicit conversion rule exists
```

Coercing every type to string can be convenient but easily hides bugs, such as appending an order object into a message without specifying the desired format.

### 5.5. Property Access and Null-Safe Operators

If `khach_hang` has type `KhachHang?` (nullable), the expression `khach_hang.ten` may be unsafe. The DSL can require a prior null check or provide a safe navigation operator such as `khach_hang?.ten`.

The result of safe access is usually an optional type, such as `String?`, rather than `String`. If the user uses that result where a definite string is required, missing values must be handled.

## 6. Type Errors in Assignments and Declarations

An assignment connects an expression to a storage location or property with a defined type.

### 6.1. Type-Valid Assignment

```text
so_luong: Integer = 5
so_luong = 8
```

Both values belong to type `Integer`, so the assignment is valid.

### 6.2. Type-Mismatched Assignment

```text
so_luong: Integer = "tám"
```

The right-hand side value has type `String`, while the variable requires `Integer`. The compiler should report both types.

### 6.3. Assigning to a Read-Only Property

Some properties are declared as read-only or derived. Assigning to them can be rejected even if the value type is correct.

```text
class DongHang {
    so_luong: Integer
    don_gia: Money
    thanh_tien: Money derived
}

dong_hang.thanh_tien = 100000 VND  # assignment error if property is derived-only
```

This can be classified as a write-permission or property-semantics error, not necessarily a pure type error. Error messages should distinguish this so users know whether to fix the type or how they update the property.

### 6.4. Assigning to Variables with Inferred Types

If the DSL infers a variable's type from its initial value, subsequent assignments must be compatible with the inferred type.

```text
ket_qua = 10
ket_qua = "hoan_tat"   # error if ket_qua was inferred as Integer
```

If the DSL allows variables to change types dynamically, behavior differs and must be specified. Do not leave users guessing whether a variable's type is fixed or changes per assignment.

## 7. Type Errors in Function Calls

A function has a type signature describing its name, parameter count and types, and return type.

### 7.1. Wrong Number of Arguments

```text
tinh_phi(khoang_cach, don_gia)
tinh_phi(8 km)  # error if the function requires two parameters
```

This is usually an arity error (wrong argument count), related to type checking yet best reported distinctly.

### 7.2. Wrong Parameter Type

```text
tinh_phi(khoang_cach: Distance, don_gia: MoneyPerDistance)

tinh_phi(8 km, "5000 VND/km")  # type error on the second argument
```

A good message should name the parameter `don_gia`, the expected type `MoneyPerDistance`, and the actual type `String`.

### 7.3. Return Type

A function with a declared return type must ensure every return path finishes with a compatible value.

```text
function lay_phi(duoc_mien_phi: Boolean) -> Money {
    if duoc_mien_phi {
        return 0 VND
    } else {
        return "30000 VND"  # error: String is not Money
    }
}
```

### 7.4. Overloaded Functions

One function name can have multiple different signatures. The compiler must select the matching version based on argument types.

```text
chuyen_doi(so_tien: Money, don_vi: Currency) -> Money
chuyen_doi(khoang_cach: Distance, don_vi: DistanceUnit) -> Distance
```

If a call matches multiple versions or matches none, the compiler should report ambiguity or no matching function. Do not pick an overload arbitrarily.

### 7.5. Generic Functions

Generic functions use type parameters for reuse across many data types:

```text
function first<T>(items: List<T>) -> T?
```

When calling `first` with `List<Money>`, type `T` is inferred as `Money` and the result is `Money?`. If a non-list value is passed, a type error occurs at the argument.

## 8. Type Errors with Collections and Generic Types

Collections such as lists, sets, and maps typically carry type parameters describing element types.

### 8.1. Typed Lists

```text
phi: List<Money> = [10000 VND, 20000 VND]
phi.add(5000 VND)       # valid
phi.add("miễn phí")    # type error
```

### 8.2. Key-Value Maps

A map can have type `Map<String, Money>`, meaning keys are strings and values are currency amounts.

```text
bang_phi: Map<String, Money>
bang_phi["NOI_THANH"] = 30000 VND
bang_phi["NGOAI_THANH"] = "tùy khu vực"  # type error
```

### 8.3. Generic Types and Type Parameters

With `List<T>`, `Map<K, V>`, or `Result<T, E>`, the type system must specify how type parameters are inferred and checked. A generic can be constrained, such as `T extends Comparable<T>`, to accept only types supporting comparison.

### 8.4. Variance

Variance governs relationships between generic types when parameter types have inheritance relationships.

- **Covariance:** `Container<Dog>` can be used where `Container<Animal>` is required in some systems.
- **Contravariance:** The reversed relationship can apply to input types such as handlers.
- **Invariance:** Two generic types are compatible only when their corresponding type parameters match.

Variance must be designed carefully because it can affect type safety when collections support write operations. Many simple DSLs choose invariance so rules remain easier to understand.

## 9. Type Errors Related to Null, Optional, and Unknown

Missing values are a common source of errors when DSLs work with real-world data.

### 9.1. Nullability

A nullable type permits null values; a non-null type does not. This can be written as:

```text
ma_van_don: String       # cannot be null
ghi_chu: String?         # may be null
```

If `ghi_chu` is used where a definite `String` is required, the type system must require a check or supplying a fallback value.

### 9.2. Optional Types

`Optional<T>` or `T?` represents a value that can be present or absent. It differs from an empty string or the number 0.

```text
ma_van_don: Optional<String>
```

To use the value, the program may need to check `isPresent`, use `orElse`, or use pattern matching.

### 9.3. Unknown and Three-Valued Logic

In query or rule DSLs, `unknown` can arise when needed data is missing. `unknown` is not the same as `false` and not necessarily the same as `null`.

For example, if `ngay_giao` is missing, the expression `ngay_giao < hom_nay` cannot yet be decided. The type system or logical semantics must specify how this value is represented and combined.

### 9.4. Null Is Not Automatically Compatible with Every Type

Allowing null everywhere reduces error-detection capability. A common design permits null only on optional types and requires checks before accessing or passing into functions that do not accept null.

### 9.5. Unsafe Unwrapping

An operator forcing value extraction from an optional can raise a runtime error if the value is absent. If the DSL provides an operation like `value!`, clearly document possible errors and consider requiring static checks.

## 10. Type Errors with Domain Types and Units of Measure

Domain-specific languages often need data types expressing meaning beyond ordinary numbers and strings.

### 10.1. Currency

`Money<VND>` and `Money<USD>` can be two distinct types or two values of the same `Money` type carrying a currency code property. Regardless of the chosen model, addition must prevent directly adding different currencies without a conversion rule.

```text
100000 VND + 50000 VND   # valid
100000 VND + 50 USD      # error without conversion context
```

### 10.2. Quantities with Units

Types `Distance`, `Duration`, `Weight`, and `Temperature` need dedicated mathematical rules. Conversion between units of the same quantity dimension, such as kilometers to meters, can be allowed, whereas converting distance to mass cannot.

### 10.3. Domain Identifiers

`OrderId`, `CustomerId`, and `ProductId` may all hold strings, yet should be distinguished if mixing them up causes business errors.

```text
tim_don_hang(id: OrderId)
id_khach_hang: CustomerId

tim_don_hang(id_khach_hang)  # type error if the two ID types are distinct
```

### 10.4. Enums and Statuses

A status property accepts only values belonging to its defined enum. Assigning an arbitrary string or an enum value of another type is a type error.

```text
trang_thai: TrangThaiDonHang = DA_GIAO
trang_thai = "đã giao"  # error without explicit conversion
```

### 10.5. Domain Types and Valid Operations

Domain types should publish meaningful operators. For example, `Date + Duration` can be valid; `Date + Money` is invalid. `Distance / Duration` can yield `Speed`; `Weight / Volume` can yield `Density` if the DSL defines the corresponding result types.

## 11. Type Inference and Error Origins

A DSL can require users to declare all types or infer some automatically from expressions.

### 11.1. Type Inference

Example:

```text
so_luong = 5
ten_khach = "An"
```

The compiler can infer `so_luong: Integer` and `ten_khach: String`. For more complex expressions, the system uses type constraints to determine unknown types.

### 11.2. Type Constraints

For the expression `x + 1`, if the type of `x` is unknown, the `+` operator generates a constraint that `x` must belong to a type supporting addition with `Integer`. If `x` is later determined to be `Date`, the system can report an error if no addition between dates and integers is defined.

### 11.3. Inference Errors

An expression may lack enough information to infer a unique type. For instance, an empty list `[]` does not reveal its element type. The DSL may require an annotation `List<Money>` or infer it from usage context.

### 11.4. Cascading Errors

One initial type error can leave many subsequent expressions unable to determine their types. For example, variable `x` is assigned the wrong type and then used in five other operations. If the compiler reports five independent errors without pointing out the root error, the user struggles to fix it.

The compiler should distinguish root errors from secondary errors caused by unresolved types, avoiding redundant messages.

## 12. Type Conversion and Casting

Type conversion changes a value from one type to another. Conversions can be automatic or explicit.

### 12.1. Implicit Conversion

Some type systems permit safe conversions such as `Integer` to `Decimal`:

```text
so_thap_phan: Decimal = 5
```

If no information is lost, the conversion can be accepted automatically. However, rules must be consistent so an expression is not interpreted differently across contexts.

### 12.2. Explicit Conversion

Users can request conversions explicitly:

```text
gia_tri = to_decimal(so_nguyen)
ngay = parse_date("2026-11-20")
```

Explicit conversion expresses author intent and highlights where formatting errors or data loss could arise.

### 12.3. Lossy Conversions

Converting `Decimal` to `Integer` can lose the fractional part. Converting a large number to a smaller type can overflow. Converting an instant to a date can drop time-of-day and timezone info.

Such conversions should be explicit and include rounding rules, range checks, or warnings.

### 12.4. Invalid Casts

Not every pair of types can convert. Converting `Customer` into `Money` makes no sense unless the domain defines a specific transformation.

### 12.5. Unit Conversion

Unit conversion is a special case of domain type conversion:

```text
5 km -> 5000 m
```

Unit conversions must preserve quantity and precision. Currency conversion differs from ordinary measurement units because it requires exchange rates, rate sources, and effective timestamps.

## 13. Type Compatibility and Subtyping

A value can be used where another type is expected if the type system defines a compatibility relationship.

### 13.1. Subtyping

If `NhanVien` is a subtype of `Nguoi`, a `NhanVien` value can be used where `Nguoi` is required under substitution rules.

```text
class Nguoi {
    ten: String
}

class NhanVien extends Nguoi {
    maNhanVien: String
}

gui_thong_bao(nguoi: Nguoi)
gui_thong_bao(nhan_vien)  # valid if NhanVien <: Nguoi
```

The notation `NhanVien <: Nguoi` means `NhanVien` is a subtype of `Nguoi`.

### 13.2. Substitution Principle

A subtype must be substitutable for its supertype without breaking contracts expected by callers. If a subtype weakens input conditions or unexpectedly alters outputs, substitution can be unsafe.

### 13.3. Structural Typing and Nominal Typing

In nominal typing, compatibility between two types is based on declared relationships such as type names or inheritance. In structural typing, two types can be compatible if they share the same required structure.

For example, two records having properties `ma: String` and `ten: String` can be treated as compatible in a structural system. In a nominal system, they remain two different types without a declared relationship.

### 13.4. Errors from Incompatible Subtype Relationships

If a function requires `Nguoi` yet receives a type with no subtype relationship or lacking the required structure, the compiler reports an error. Conversely, do not downcast a supertype to a subtype without checking the actual runtime type.

## 14. Distinguishing Type Errors from Other Error Categories

Not every data-related error is a type error. Proper classification makes error messages and fixes more accurate.

| Error Kind | Example | Nature |
|---|---|---|
| Syntax error | Missing `}` | Text structure violates grammar |
| Name resolution error | Using undeclared variable `tong_tienn` | Name not found in environment |
| Type error | Adding `Money` and `Date` | Types incompatible with operation |
| Domain error | Negative mass when domain requires positive | Value has right type yet violates business rule |
| Permission error | Role not allowed to approve | Caller lacks authorization for action |
| Runtime/infrastructure error | Data service timeout | Execution environment fails to complete operation |

For example, `khoi_luong = -2 kg` may not be a type error because `-2 kg` still has type `Weight`. It is a domain error if the model requires positive weight. Conversely, `khoi_luong = "nặng"` is a type error because a string is incompatible with `Weight`.

## 15. Writing Good Type Error Messages

Error messages are an important part of the DSL user experience. Authors need to know what is wrong, where it is wrong, and how to fix it.

### 15.1. Message Components

A helpful message usually contains:

- A stable error code so tools can categorize it.
- A brief description in clear language.
- File, line, column, or relevant source span.
- The offending expression or call.
- Expected type.
- Actual type.
- Related parameter or operand, if applicable.
- A safe fix suggestion when sufficient information exists.

Example:

```text
DSL-TYPE-004: Cannot add Money and Date.
At: shipping-policy.dsl, line 12, column 18
Expression: tong_tien + ngay_giao
Left type: Money<VND>
Right type: Date
Supported types: Money<VND> + Money<VND>
Hint: Check whether ngay_giao was used by mistake for another property name.
```

### 15.2. Do Not Merely Say "Type Mismatch"

Messages like `Type mismatch` or `Invalid expression` are too generic. State type names, location, and the offending operation.

### 15.3. Fix Suggestions Must Be Grounded

The compiler can suggest similarly named properties or explicit conversions when valid conversions exist. Do not auto-modify source code or auto-convert `String` to `Money` without sufficient evidence of format and currency.

### 15.4. Linking Cascading Errors

If an expression fails type inference due to an earlier error, the message should link to the root error and avoid repeating the same issue at every usage site.

### 15.5. Distinguishing Warnings from Errors

A conversion may lose precision yet still be permitted in some mode. The system can emit a warning instead of an error if the specification allows it. Warnings must state the risk and how to write it more explicitly.

## 16. Recovering from Type Errors

In editors or interactive development environments, the compiler often needs to keep analyzing so it can show multiple errors at once. This is error recovery, which differs from allowing an ill-typed program to execute.

### 16.1. Error Type

A compiler can assign a special type such as `ErrorType` to an erroneous expression. Subsequent operations can propagate `ErrorType` without emitting a flood of secondary errors.

For example, if `a + b` is ill-typed, the expression `a + b + c` does not necessarily need to generate a new error for the second addition once the first error left the intermediate type undetermined.

### 16.2. Continuing Analysis

The parser and type checker can skip an erroneous region or use error nodes to continue checking independent declarations. This helps IDEs surface multiple diagnostics in one pass.

### 16.3. Do Not Execute Programs with Serious Errors

Recovery is meant to assist analysis and editing. It does not mean the runtime should run programs containing `ErrorType` or invalid types. Before execution, there must be a verification gate confirming the program passed required checks.

### 16.4. Limiting Error Counts

A file can produce many cascading errors. Tools can cap the number of diagnostics, group similar errors, and prioritize root errors to keep output readable.

## 17. Designing Type Systems to Reduce Errors

The goal is not to make all errors disappear, but to make invalid usages hard to express, easy to detect, and easy to fix.

### 17.1. Use Specific Domain Types

Instead of using `String` for every ID, define `OrderId`, `CustomerId`, and `ProductId`. Instead of using `Decimal` for every quantity, define `Money`, `Distance`, `Weight`, and `Percentage`.

### 17.2. Prefer Static Checking for Stable Structures

If the DSL has clear schemas and type declarations, catch type mismatches before running. External data still needs runtime validation at system boundaries.

### 17.3. Restrict Implicit Conversions

Implicit conversions should be permitted only when safe, intuitive, and lossless. Conversions that can lose data or depend on context should be written explicitly.

### 17.4. Design Nullability Clearly

Distinguish nullable and non-null types. Require checking before using optional values where definite values are needed.

### 17.5. Define Operators by Type

Every operator needs an operand-type and result-type table. Avoid allowing operations merely because everything can be coerced to string or number.

### 17.6. Clear Function Contracts

Declare parameter types, return types, generic constraints, and error behavior. For domain functions, documentation should explain units and parameter meanings.

### 17.7. Tailor Error Guidance to Domain Users

Messages should use terminology domain experts understand. For instance, "Weight value requires type Weight; received Date" is more helpful than an unexplained internal code.

## 18. Type Checking Workflow in a DSL Pipeline

A typical pipeline places type checking after parsing and name resolution:

```mermaid
flowchart TD
    A[Source DSL] --> B[Lexer and Parser]
    B --> C[AST]
    C --> D[Name Resolution]
    D --> E[Type Checking / Inference]
    E --> F{Type errors?}
    F -->|Yes| G[Emit diagnostics and stop execution]
    F -->|No| H[Check domain constraints]
    H --> I[Compile or execute]
```

### 18.1. Lexer and Parser

This stage verifies whether text conforms to syntactic structure. The parser can construct an AST even before variable names or expression types are known.

### 18.2. Name Resolution

Name resolution looks up variables, functions, classes, properties, and modules. Nonexistent names are usually reported as reference errors prior to type checking.

### 18.3. Type Checking and Inference

The type checker assigns or infers types for AST nodes, checks operations, and compares against expected types. When incompatibilities are found, it emits diagnostics.

### 18.4. Domain Validation

Once types are valid, the validator checks domain constraints such as thresholds, statuses, permissions, or relationships. A value can be well-typed yet still violate domain rules.

### 18.5. Runtime Checks

Conditions depending on live data still need runtime checks—for example, whether an API value has the right type, whether a currency code is supported, and whether a referenced entity exists.

## 19. Comprehensive Example: Type Errors in a Delivery Policy DSL

Suppose a DSL has the types:

```text
type Money = { amount: Decimal, currency: Currency }
type Distance = Quantity<Length>
type Weight = Quantity<Mass>
type OrderId = Identifier<Order>

class DonHang {
    maDon: OrderId
    tongTien: Money
    khoangCach: Distance
    khoiLuong: Weight
    trangThai: TrangThaiDonHang
}
```

A valid policy can be written:

```text
policy giao_hang {
    free_when don_hang.tongTien >= 500000 VND
    max_weight = 20 kg

    allow_delivery_when {
        don_hang.khoiLuong <= max_weight
        AND don_hang.trangThai != DA_HUY
    }
}
```

### 19.1. Invalid Addition Type Error

```text
phi = don_hang.tongTien + don_hang.khoangCach
```

The actual types are `Money + Distance`. There is no valid addition between money and distance. Check whether the author picked the wrong property or intended to multiply distance by a unit rate.

### 19.2. Invalid Unit Comparison Error

```text
don_hang.khoiLuong <= 20 km
```

`Weight` is incompatible with `Distance`. Perhaps the author intended `20 kg`; if so, fix the literal and preserve the proper unit.

### 19.3. Identifier Type Error

```text
tim_don_hang(khach_hang.maKhachHang)
```

The function requires `OrderId`, yet the argument is `CustomerId`. Both may be strings at the storage layer, yet domain types distinguish them to prevent querying the wrong entity.

### 19.4. Optional Type Error

```text
ten_khu_vuc = don_hang.diaChi.khuVuc.ten
```

If `diaChi` or `khuVuc` can be absent, direct access can be unsafe. The DSL may require a null check or using safe access and handling the optional result.

### 19.5. Conditional Branch Error

```text
phi = if mien_phi then 0 VND else "tính theo bảng giá"
```

The true branch returns `Money`, while the false branch returns `String`. If `phi` requires type `Money`, fix the false branch to be a monetary calculation expression. If the intent is to return both a value and a message, declare a structured result type.

### 19.6. Illustrative Diagnostics Table

| Code | Expression | Expected Type | Actual Type |
|---|---|---|---|
| T001 | `Money + Distance` | Two operands of matching suitable quantity type | `Money`, `Distance` |
| T002 | `Weight <= Distance` | `Weight` with `Weight` | `Weight`, `Distance` |
| T003 | `tim_don_hang(CustomerId)` | `OrderId` | `CustomerId` |
| T004 | Assigning `String` to `Money` | `Money` | `String` |
| T005 | Conditional branches returning different types | Common result type | `Money`, `String` |

The example shows that domain types catch both programming bugs and conceptual mix-ups before policies are applied.

## 20. Testing Type Errors

Type-system testing must include both valid programs and erroneous programs. The goal is ensuring the compiler properly accepts supported cases and rejects invalid cases with helpful diagnostics.

### 20.1. Testing by Type and Operator

For each operator, create an operand-type matrix:

| Operator | Valid Cases | Cases to Reject |
|---|---|---|
| `+` | `Integer + Integer`, `Money<VND> + Money<VND>` | `Money + Date` |
| `*` | `Integer * Decimal`, `Distance * Rate` if defined | `Date * CustomerId` |
| `AND` | `Boolean AND Boolean` | `Money AND String` |
| `>=` | Two numeric types or quantities of the same dimension | `Weight >= Date` |
| `IN` | `T IN Collection<T>` | `Date IN List<Money>` |

### 20.2. Testing Assignments and Function Calls

Test valid/invalid type assignments, missing arguments, extra arguments, ambiguous overloads, wrong return types, and unsatisfied generic constraints.

### 20.3. Testing Nullability

Test checked optional access, unsafe access, null values, unknown, and default values. Verify errors surface at the proper stage.

### 20.4. Testing Domain Types

Test units of the same kind, convertible units, incompatible units, different currencies, identifiers from different domains, and different enum kinds.

### 20.5. Testing Error Messages

Do not merely assert that the compiler fails. Verify error codes, source locations, expected types, actual types, and hint contents.

### 20.6. Testing Error Recovery

For editors, test that the compiler can continue analyzing after an error without producing excessive cascading errors. Also verify that programs with severe errors are not allowed to execute.

## 21. Common Mistakes

### 21.1. Treating All Numeric Data as the Same Type

Money, distance, weight, and duration may all be stored as numbers yet are not arbitrarily interchangeable. Use domain types and units.

### 21.2. Overly Broad Implicit Coercion

Automatically converting strings, dates, money, and enums into other types can hide data errors. Permit only safe conversions with clear meaning.

### 21.3. Confusing Type Errors with Domain Errors

A negative value may be a valid numeric type yet violate a business constraint. Distinguish type errors from domain errors so messages are accurate.

### 21.4. Checking Types Only at Runtime

If most structure can be known ahead of time, static checking catches errors early and reduces runtime failures. Values depending on external sources still need runtime validation.

### 21.5. Failing to Define Nullability

If it is unclear whether a property can be null, users will not know when to check. Optional types should be explicit in the model.

### 21.6. Overly Generic Error Messages

Messages omitting expected and actual types force users to trace the program manually. Diagnostics should attach to expressions and source positions.

### 21.7. Emitting Too Many Cascading Errors

One root error can leave many subsequent expressions unable to infer types. The compiler should use an error type or recovery mechanism to cut duplicate messages.

### 21.8. Neglecting to Test Domain Types

Testing only Integer and String misses critical DSL bugs such as wrong currency, wrong unit, mixed-up identifiers, or incompatible statuses.

## 22. Key Terms to Remember

| Term | Meaning |
|---|---|
| Type Error | Using a value incompatible with the type required by an operation |
| Type System | Set of rules defining and checking program types |
| Static Typing | Checking types prior to execution |
| Dynamic Typing | Checking types based on actual runtime values |
| Type Judgment | Formal judgment stating what type an expression has |
| Type Environment (`Gamma`) | Environment holding type information for names and declarations |
| Type Inference | Deducing types from expressions and context |
| Type Conversion | Transforming a value from one type to another |
| Coercion | Automatic type conversion under language rules |
| Subtyping | Subtype relationship allowing substitution for a supertype under a contract |
| Generic Type | Type with type parameters such as `List<T>` |
| Nullability | Whether a value can be null |
| Optional Type | Type representing a value that can be present or absent |
| Error Type | Special type used to recover analysis after an error |
| Variance | Compatibility rules between generic types with related parameters |
| Domain Type | Type representing a domain-specific concept or quantity |
| Type Checker | Component verifying type validity |

A type error indicates that a program is combining values or operations in a way not permitted by the type system. In a DSL, a good type system should reflect both general-purpose data types and domain concepts such as currency, units of measure, status, and identifiers. When typing rules, conversions, nullability, and error messages are clearly defined, many mistakes can be caught before execution and users can fix them using concrete information rather than guesswork.
