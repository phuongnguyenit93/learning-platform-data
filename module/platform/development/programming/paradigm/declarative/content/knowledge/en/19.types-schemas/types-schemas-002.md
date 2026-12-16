# Static Typing, Dynamic Typing, and When Invalid Specifications Are Detected

When describing a computation, query, rule, or desired state, a system must define which data is allowed to appear and which operations make sense on that data. Part of the contract is expressed through data types; another part resides in schemas, business conditions, constraints, or the execution environment.

In a static type system, many type errors can be detected before the program runs. In a dynamic type system, a value's type is checked when the operation is actually executed. However, one should not conclude that static typing catches every invalid specification or that dynamic typing cannot be checked early. A statically typed program still needs to validate external data and business conditions at runtime; a dynamically typed language can still be analyzed beforehand using type checkers, linters, or schema validators.

What matters is distinguishing **when checking happens** from **the kind of contract being checked**. A parser checks syntax; a type checker checks type compatibility; a schema validator checks structure and value domains; domain logic checks business rules; and the engine or external system confirms whether the request can be executed in the current environment.

This lesson compares static and dynamic typing, identifies different classes of errors, and connects error detection timing to SQL, Java Streams, logic/constraints, configuration DSLs, and desired state.

## 1. Static and dynamic typing are about when types are checked

A type system specifies which values can be assigned to variables, passed into functions, returned from functions, or used with an operation. It also defines when a program is considered type-valid.

### 1.1. Static typing

In a static type system, types are determined and checked before executing the corresponding program section, usually during compilation or static analysis.

Java example:

~~~java
String name = "Ada";
int count = name;
~~~

The compiler reports an error because a `String` value cannot be assigned directly to an `int` variable. The program does not need to run up to the assignment line to discover this error.

A function with a type signature:

~~~java
int add(int left, int right) {
    return left + right;
}
~~~

The compiler checks function calls and expressions against known types. If `add` is called with `String` and `int` arguments, Java rejects it at compile time.

Common benefits:

- Early detection of many type-compatibility errors.
- IDE tooling can provide autocomplete and type-based refactoring.
- Clearer function and module contracts.
- The compiler can optimize based on type information.
- Many errors are caught before program deployment.

However, static typing does not guarantee real data is always valid. A string read from HTTP can still be empty; an integer can still be negative; an ID may not exist in the database; a transaction can still be rejected by an external system.

### 1.2. Dynamic typing

In a dynamic type system, types are attached to values at runtime and operations are checked upon execution. A variable can sequentially reference values of different types.

Python example:

~~~python
value = 10
value = "ten"
value = [1, 2, 3]
~~~

The name `value` is not bound to a single static type. The runtime determines the type of the object currently referenced.

An incompatible operation can fail at runtime:

~~~python
price = "100"
total = price + 25
~~~

Python raises `TypeError` when attempting addition between a string and an integer.

Common benefits:

- Flexible when handling data with changing structures.
- Easy to prototype ideas and write concise code.
- Well suited for certain DSLs, scripting, and heterogeneous data processing.
- The runtime can support data types generated from inputs or plugins.

In return, some errors only surface when a specific code path runs. If a branch is rarely tested, a type error can linger long before being triggered.

### 1.3. Direct comparison

| Aspect | Static typing | Dynamic typing |
|---|---|---|
| When are types primarily checked? | Before running, usually at compile time | When the operation is executed |
| Variable/expression types | Determined in the static type model | Values have runtime types; variables can reference different types |
| Example languages | Java, C#, Rust, Kotlin | Python, Ruby, JavaScript |
| Type mismatch errors | Usually blocked before runtime | Can appear at runtime |
| Tooling | Compiler, static analyzer, IDE | Runtime, tests, optional linter/type checker |
| Flexibility | Type contracts are usually clear and strict | Easy to work with values of varying shapes |
| Limitations | Does not automatically prove all business rules | May defer error detection to specific execution paths |

This table describes general tendencies, not absolute boundaries. A language can have a static type system while still performing runtime checks; a dynamic language can be augmented with static type analysis.

## 2. Static typing does not mean compiled, and dynamic typing does not mean interpreted

These are two orthogonal concepts:

- **Static/dynamic typing** describes how and when the type system checks the program.
- **Compiled/interpreted execution** describes how the program is translated and executed.

Java is typically compiled to bytecode and has a static type system. Python is typically executed via a runtime and has a dynamic type system. However, you cannot generalize that compiled always means static or interpreted always means dynamic.

A dynamic language can still be compiled to bytecode or machine code. A static language can still perform additional checks at runtime.

For instance, the Java compiler checks static types, yet the runtime still checks unsafe reference casts, null dereferences, and other conditions. Conversely, Python can be analyzed ahead of time using tools like a type checker even though the interpreter does not enforce type hints by default.

## 3. Inferred types (type inference) can still be static typing

Authors do not always have to write types explicitly. The compiler can infer types from expressions and context.

Java example:

~~~java
var customerName = "Linh";
var quantity = 3;
~~~

The compiler infers `customerName` has type `String` and `quantity` has type `int`. After inference, expressions are still checked under the static type system.

Similarly:

~~~java
var names = List.of("Ada", "Grace");
~~~

The compiler infers the element type and appropriate collection type from the arguments. Omitting explicit type annotations from source code does not turn Java into a dynamically typed language.

Type inference reduces repetitive syntax while the type checker continues enforcing compatibility.

### 3.1. Inference has limits

The compiler can only infer when sufficient information is available. For ambiguous expressions, explicit types or contextual information may be required.

In languages with generics, lambdas, or overloading, inference must also solve type constraints. When the constraint system has no unique solution or violates language rules, the compiler reports an error.

### 3.2. Static types can be checked at multiple levels

A project may use:

- The compiler checking mandatory language types.
- A static analyzer checking nullability, resource usage, or extra rules.
- A linter checking conventions.
- Annotation processors or compiler plugins checking specialized contracts.
- Tests verifying actual behavior.

These tools complement each other. A program that compiles successfully only passes the configured checks; it does not mean every property is correct.

## 4. Dynamic languages can still use type checkers before running

Python is a clear example of the distinction between runtime typing and static analysis.

~~~python
def total(prices: list[int]) -> int:
    return sum(prices)

result = total([10, 20, 30])
~~~

Type hints `list[int]` and `-> int` describe the type contract. Tools such as mypy or Pyright can inspect calls and catch:

~~~python
result = total(["10", "20"])
~~~

However, the default Python runtime does not automatically enforce all type hints. If the program runs this line, an error may occur when `sum` performs addition unsupported for strings in that manner.

Therefore, distinguish:

- The language's runtime type system.
- Type annotations written in source code.
- External static type checkers.
- Actual runtime validation invoked when receiving data.

Type hints help IDEs and static checkers understand intent, but they do not automatically validate JSON, database rows, or network requests.

### 4.1. JavaScript and TypeScript

JavaScript is dynamically typed. TypeScript adds a static type system over source code and typically strips most type information when compiled to JavaScript.

~~~typescript
function add(left: number, right: number): number {
  return left + right;
}
~~~

The TypeScript compiler can reject wrongly typed calls before runtime. However, type annotations do not automatically exist as runtime checks in the JavaScript output.

For example:

~~~typescript
const payload = JSON.parse(responseText) as {
  id: string;
  quantity: number;
};
~~~

`as` is a type assertion to the compiler; it does not check whether the actual payload has `id` as a string or `quantity` as a number. If external data is wrong, the program can still receive an improperly shaped object.

Use a runtime schema validator or explicit validation code at untrusted data boundaries.

## 5. Static, dynamic, and gradual typing

Not all languages fall strictly at one extreme. Some languages and tools support gradual typing, allowing statically typed regions to coexist with flexible regions.

For example, Python allows type hinting part of a program:

~~~python
def normalize_name(name: str) -> str:
    return name.strip().title()

def process_payload(payload):
    # This region has not declared a type contract yet.
    return normalize_name(payload["name"])
~~~

A static checker can analyze `normalize_name` more thoroughly than `process_payload`. The depth of checking depends on tool configuration and strictness.

Gradual typing is useful when:

- Incrementally migrating a dynamic codebase to typed code.
- Integrating libraries that lack complete type information.
- Keeping flexibility at boundaries where data shape varies.
- Increasing check rigor on critical business logic first.

However, a statically typed region does not guarantee incoming data is valid. Validate at boundaries before trusting type assertions or casts.

## 6. Structural typing and nominal typing

Beyond check timing, type systems also differ in how they determine whether a value conforms to a type.

### 6.1. Nominal typing

In nominal typing, compatibility is based on type names and explicit declarations such as inheritance or interface implementation.

Java example:

~~~java
interface Payable {
    Money amountDue();
}

class Invoice implements Payable {
    public Money amountDue() {
        return total;
    }
}
~~~

`Invoice` conforms to `Payable` because the class declares it implements that interface and satisfies the contract.

Another class with a method of the same name that does not declare the corresponding relationship does not implicitly become `Payable` in Java.

### 6.2. Structural typing

In structural typing, compatibility is based on shape or required members.

TypeScript example:

~~~typescript
type HasName = {
  name: string;
};

function greet(value: HasName) {
  return "Hello " + value.name;
}

const customer = {
  name: "Mai",
  id: "C-1"
};

greet(customer);
~~~

The `customer` object has a `name` member of type `string`, so it conforms to `HasName`. There is no need to declare `implements HasName` on the object literal.

Structural typing fits shaped data, object composition, and many APIs. Nominal typing helps distinguish concepts with similar shapes but different meanings—for example, `CustomerId` and `OrderId` are both `String`s but should not be interchangeable.

### 6.3. Structural types do not replace business rules

An object having `id`, `quantity`, and `price` fields may still not be a valid order. `quantity` could be `0`, `price` could be negative, or the customer might not be allowed to place orders.

A type checker verifies data shape against the type contract; domain validation verifies whether data is valid according to business rules.

## 7. Distinguishing syntax errors, type errors, and semantic errors

The phrase "invalid specification" often lumps together many error categories. To know when an error is detected, determine which class it belongs to.

| Error kind | Description | Example | Typical detection time |
|---|---|---|---|
| Lexical/syntax error | Text does not follow grammar | Missing brace, malformed JSON comma | Parse |
| Name/resolution error | Name or symbol does not exist | Calling an undeclared method | Compile/type resolution |
| Type error | Operation incompatible with type | Adding `String` and `int` in Java | Static check or runtime |
| Static semantic error | Violation of statically checkable rules | Wrong return type, invalid modifier | Compile/static analysis |
| Schema validation error | Structure or value violates schema | Missing required field | When validator runs |
| Domain rule violation | Violates business rules | Empty order | When domain logic evaluates |
| Constraint unsatisfiable | Constraints cannot all hold together | `x > 10` and `x < 3` | When solver checks |
| Environment/runtime error | External conditions unmet | Missing permission, exhausted quota, database unavailable | Runtime/deployment |
| Temporal/concurrency error | Result depends on state or timing | Resource modified between check and use | Runtime |

An error may be caught earlier or later depending on the tool and when sufficient data is available. For instance, a JSON schema can be validated upon receiving a request, in CI, when loading config, or before deployment.

## 8. Error detection pipeline in a specification

A typical pipeline may consist of:

~~~text
Text / source / request
          |
          v
     Lexing + Parsing
          |
          v
   Name & type resolution
          |
          v
   Static semantic checks
          |
          v
   Schema / domain validation
          |
          v
     Plan / interpretation
          |
          v
    Runtime execution
          |
          v
 External state / permissions /
 quota / availability / effects
~~~

Not every system has all steps or runs them in this exact order. Some schema validation occurs at a runtime boundary; some constraints are solved during planning; some conditions are only known after calling external systems.

The key point is that each layer can only check what it knows:

- The parser knows grammar.
- The type checker knows type declarations and type rules.
- The schema validator knows the schema and payload.
- The domain model knows programmed business rules.
- The solver knows variables, domains, and constraints.
- The runtime knows data, state, and resources at execution time.

## 9. When are errors detected in a static type system?

In a static type system, the compiler can reject a program if an expression does not conform to the type system.

For example:

~~~java
int quantity = "five";
Money total = quantity * 100;
~~~

Two errors can be detected at compile time:

- `String` cannot be assigned to `int`.
- The result of multiplying integers does not automatically become `Money` without an appropriate conversion.

The compiler does not need to know sales business logic. It simply applies Java type rules.

### 9.1. Name and API errors

~~~java
customer.getAdress();
~~~

If `Customer` does not have a `getAdress` method, the compiler can report a missing symbol error. This is a resolution error, usually detected before runtime.

### 9.2. Generic errors

~~~java
List<String> names = new ArrayList<Integer>();
~~~

The Java compiler rejects this because type arguments are incompatible.

Generics help the compiler verify type relationships in source code. However, due to type erasure, some generic type information is unavailable at runtime. Using raw types or unchecked casts can bypass part of the checking:

~~~java
List raw = new ArrayList<Integer>();
raw.add(42);

List<String> names = raw;
String first = names.get(0); // ClassCastException may occur at runtime
~~~

An unchecked warning signals that part of the type contract has been bypassed. Ignoring warnings can cause failures later when retrieving and casting elements.

### 9.3. Null and boundary values

The `String` type in Java does not itself guarantee a variable is non-null. A call like:

~~~java
String name = null;
int length = name.length();
~~~

still compiles, yet throws `NullPointerException` at runtime.

Similarly, `int quantity` can be `0` or negative. The `int` type does not express the condition that `quantity` must be greater than `0`. Additional validation, value objects, or constraints are needed.

### 9.4. Successful compilation does not mean the specification is wholly valid

A program can compile yet still:

- Read a nonexistent file.
- Fail to connect to the database.
- Lack permission to access a resource.
- Send requests to the wrong endpoint.
- Compute results that violate policy.
- Encounter race conditions.
- Fail performance requirements.

Static typing addresses one class of errors; it does not prove the entire program correct.

## 10. When are errors detected in a dynamic type system?

In a dynamic type system, certain operations can only be verified when the runtime knows the actual object.

For example:

~~~python
def average(values):
    return sum(values) / len(values)

average([10, 20, 30])
average(["10", "20", "30"])
~~~

The first call succeeds. The second call fails when `sum` performs addition unsupported for strings in that manner.

If code does not exercise the second branch in tests or production, the error may remain undetected.

### 10.1. Duck typing

Some dynamic languages prioritize whether an operation can be performed over a specific type name. This approach is often summarized as "if an object has the needed behavior, it can be used."

For example:

~~~python
def render(item):
    return item.to_html()
~~~

`render` does not require a specific class. It only assumes `item` has a `to_html` method.

This is flexible, but if an object lacks that method, the error appears at call time. Protocols or static type checkers can describe this contract before running.

### 10.2. Runtime type checks

Dynamic languages can check types explicitly:

~~~python
def set_quantity(value):
    if not isinstance(value, int):
        raise TypeError("quantity must be an integer")
    if value <= 0:
        raise ValueError("quantity must be greater than 0")
~~~

Runtime checks help protect boundaries, especially when data comes from JSON, plugins, or users.

### 10.3. Supplementary static analysis for dynamic languages

A type checker can catch some incorrect calls before running. However, if code uses `Any`, lacks annotations, or uses libraries missing type information, detection coverage decreases.

The strictness level and quality of type stubs directly affect checking scope.

## 11. Type systems, schemas, and validation are different contracts

These concepts are related but do not replace each other.

| Mechanism | Description | Example |
|---|---|---|
| Type system | Which values and operations are type-compatible | `String`, `int`, `Order` |
| Schema | Acceptable data structure | JSON Schema, XSD, Avro schema |
| Domain invariant | Condition that must always hold in the business model | `Order` is non-empty |
| Policy/rule | Condition deciding whether an action is allowed | Only the owner or manager can cancel |
| Constraint | Relationship that must hold across variables/values | `startDate <= endDate` |
| Environment contract | External system conditions that must be met | Database exists, quota is sufficient |

A schema may require `quantity` to be an integer with a minimum of 1. However, that schema does not verify that the product exists or that the customer is allowed to purchase it.

An `Order` type may ensure an object contains the required fields, yet if its constructor does not enforce invariants, the object can still hold invalid business data.

### 11.1. Schema validation usually occurs at boundaries

JSON Schema example:

~~~json
{
  "type": "object",
  "required": ["productId", "quantity"],
  "properties": {
    "productId": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    }
  },
  "additionalProperties": false
}
~~~

A validator can detect:

- Missing `productId` or `quantity`.
- `productId` is not a string.
- `quantity` is not an integer.
- `quantity` is less than 1.
- Disallowed properties are present.

However, a validator only takes effect when invoked on a payload. Merely having a schema file does not automatically validate every request.

### 11.2. Structural validation and semantic validation

A payload can be structurally valid yet semantically wrong:

~~~json
{
  "startDate": "2026-12-20",
  "endDate": "2026-12-10"
}
~~~

If the schema only checks that both fields are date-formatted strings, the payload may pass. The rule `startDate <= endDate` requires a validator supporting cross-field relationships or separate domain logic.

Even when dates are valid, the system must still check whether a room is available. That depends on external data and the time of checking.

## 12. SQL: column types, query checks, and data constraints

SQL combines multiple layers of checking.

### 12.1. Syntax and query type checks

The database parser checks statement syntax. The query analyzer can resolve table names, column names, functions, and expression types before execution.

For example:

~~~sql
SELECT quantity * unit_price AS line_total
FROM order_lines;
~~~

If `quantity` is an integer and `unit_price` is numeric, the database can determine the result type according to the DBMS rules.

If a column name does not exist, an error can appear during the parse/prepare stage before the query reads data.

### 12.2. Data constraints checked on write

~~~sql
CREATE TABLE order_lines (
    order_id VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0)
);
~~~

`CHECK`, `NOT NULL`, `UNIQUE`, and `FOREIGN KEY` are constraints enforced by the database during data operations according to DBMS rules.

A SQL statement can be syntactically and type-valid, yet `INSERT` still fails because `quantity` is 0 or the foreign key does not exist.

### 12.3. A valid query does not guarantee results

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

The query can be valid yet return zero rows. This is neither a type error nor a syntax error; it is the result of the current data.

### 12.4. Differences across DBMS engines

Type strictness, coercion, and schema enforcement vary across database engines. Some systems enforce strict column types; others use type affinity or allow broader implicit conversions.

Do not assume all SQL engines reject the same bad data at the same time. Rely on the semantics of your specific DBMS and test migrations/constraints on the target engine.

## 13. Java Streams: checked statically, data evaluated at runtime

The Java Stream API uses generic types to describe the element types of a pipeline.

~~~java
List<String> names = List.of("Ada", "Grace");

List<Integer> lengths = names.stream()
    .map(String::length)
    .toList();
~~~

The compiler knows:

- The input stream has `String` elements.
- `String::length` returns `int`.
- The `map` pipeline produces `Stream<Integer>`.
- `toList` returns `List<Integer>`.

If `String::length` is replaced by a method incompatible with `String`, the compiler typically catches the error.

### 13.1. Predicates are type-checked, while results depend on runtime data

~~~java
List<String> activeNames = names.stream()
    .filter(name -> !name.isBlank())
    .toList();
~~~

The compiler verifies that the lambda takes a `String` and returns a `boolean`. However, whether a specific name is blank is only evaluated when the pipeline executes.

### 13.2. Lazy evaluation shifts when errors surface

Intermediate operations like `map` and `filter` typically build a lazy pipeline. Terminal operations like `toList`, `count`, or `forEach` trigger evaluation.

~~~java
Stream<String> stream = names.stream()
    .map(name -> {
        if (name == null) {
            throw new IllegalArgumentException("name is null");
        }
        return name.toUpperCase();
    });
~~~

Creating the pipeline does not necessarily run the lambda. The exception only appears when a terminal operation consumes the stream and a `null` element is processed.

This shows that error detection timing depends not only on static vs. dynamic typing, but also on when the engine evaluates expressions.

### 13.3. Generics do not automatically validate external data

A `List<String>` obtained from an API or deserialization does not by itself prove every runtime element is a `String` if data passed through raw types, unchecked casts, or type-unsafe libraries.

Validate at boundaries and avoid suppressing unchecked warnings arbitrarily.

## 14. Logic and constraint solving: model errors vs. type errors

In logic or constraint programming, authors declare facts, rules, variables, and relationships to satisfy. The engine infers or searches for solutions.

For example:

~~~text
x is an integer
1 <= x <= 10
x > 20
~~~

Each expression can be syntactically and type-valid. Yet the constraint set has no solution because no integer can simultaneously lie between 1 and 10 and be greater than 20.

This is an **unsatisfiable constraint set**, not a syntax error or type error.

### 14.1. Distinguishing an invalid model from an unsatisfiable model

- Invalid model: violates grammar, uses undeclared variables, assigns invalid types, or breaks solver rules.
- Unsatisfiable model: structurally/type-valid model whose constraints contradict each other.
- Satisfiable model: at least one solution exists.
- Optimal solution: solutions exist and the solver found an optimal one with respect to an objective.
- Unknown/timeout: the solver could not reach a conclusion within resource or time limits.

Do not conflate timeout with unsatisfiable. Failing to find a solution within a limit does not prove no solution exists.

### 14.2. Some errors are only found during solving

A constraint may be syntactically and type-valid yet conflict with other constraints. Detecting this may require running the solver.

For small models, consistency can be checked upfront. For large models, the solver may return an unsat core or diagnostics to locate conflicting constraint groups, depending on the tool.

### 14.3. Constraints may depend on runtime data

A scheduling problem may have fixed variables and rules, while staff lists, leave days, and resources only arrive after loading data. Final validity can only be determined once the solver receives complete inputs.

## 15. DSLs and configuration: valid parsing is not enough

A DSL typically has multiple contract layers:

1. Grammar determines whether text can be parsed.
2. Name resolution determines whether references exist.
3. Type checking determines whether expressions are type-compatible.
4. Schema/domain validation checks fields and rules.
5. Interpreter/engine evaluates the specification.
6. Runtime checks feasibility in the current environment.

Configuration example:

~~~yaml
service:
  name: catalog-api
  replicas: 3
  image: registry.example/catalog-api:2.4.1
~~~

A parser can read YAML into a mapping. A schema can check that `replicas` is a positive integer, `name` is a string, and `image` is non-empty.

Yet that does not verify:

- The image exists in the registry.
- The cluster has enough CPU and memory.
- The submitter has permission to deploy.
- Ports do not conflict.
- The service actually reaches Ready state.

### 15.1. YAML is not a type checker

YAML is a representation format. It has rules for parsing scalars, mappings, and sequences, but knows nothing about the meaning of `replicas` or `image`.

The application needs a schema or model binding to check types and semantics. A scalar parsed as a number can still fall outside the allowed range.

### 15.2. Unknown fields and defaults

If a schema permits arbitrary fields, a typo such as `repilcas` may be ignored and the application may silently use an unexpected default.

If omitted, `null`, and empty fields mean different things, define them explicitly. Defaulting can happen during parsing, model binding, validation, or on the API server. Do not let layers guess differently.

## 16. Desired state: validation first, reconciliation second

A desired-state system typically receives a target-state specification, validates structure and policy, and then a controller works to drive actual state toward desired state.

~~~text
Manifest
   |
   v
Parse
   |
   v
Schema / type validation
   |
   v
Policy / authorization checks
   |
   v
Store desired state
   |
   v
Controller reconciliation
   |
   v
Observed state and conditions
~~~

A manifest can pass schema validation yet fail to deploy due to insufficient resources, an unreachable image, or an unready dependency.

This is the difference between:

- A syntactically and type-valid specification.
- A request permitted by policy.
- A request feasible in the environment.
- Whether actual state has converged.

A controller can retry as conditions change. A state not yet Ready does not necessarily mean the manifest is wrong; the system may be waiting on resources or dependencies.

### 16.1. Admission validation and runtime conditions

An API server can reject a manifest on submission if schema or admission policy fails. The controller then watches accepted resources and updates status/conditions.

Do not use a single `valid` field to represent every stage. Distinguish `accepted`, `scheduled`, `provisioned`, `ready`, or `failed` according to system semantics.

## 17. Why earlier error detection is usually cheaper

Errors detected closer to their origin generally have better context and cause fewer cascading effects.

For example:

- A syntax error can pinpoint the exact invalid character position.
- A type error can show expected and actual types.
- A schema error can point to the JSON path and offending value.
- A domain error can identify the unsatisfied business rule.
- A runtime integration error may only appear after calling an external service.

However, not every rule can be checked early. Checking permissions, inventory, or quotas requires authoritative data at decision time. Forcing everything into static analysis can produce wrong or stale results.

The principle is **move checks to the earliest time at which sufficient information and reliable authority are available**.

### 17.1. What should static checks handle?

Suited for:

- Syntax.
- Symbol and API names.
- Type compatibility.
- Certain nullability and flow rules.
- Annotation/DSL contracts analyzable from source.
- Dependency cycles determinable from a graph.
- Fixed schemas and known structures.
- Static coding and security rules.

### 17.2. What do runtime checks remain necessary for?

Suited for:

- Payloads from users or networks.
- Current database state.
- Changing permissions and policies.
- Resources, quotas, and availability.
- External system call results.
- Race conditions and concurrency.
- Invariants that must be protected during state changes.
- Time-dependent conditions.

## 18. Risks of over-trusting types or schemas

### 18.1. Type assertions are not validation

TypeScript example:

~~~typescript
const user = JSON.parse(text) as User;
~~~

This is only an assertion to the compiler. No step checks whether the JSON actually has all `User` fields.

Parse to `unknown` first and then validate:

~~~typescript
const raw: unknown = JSON.parse(text);

if (!isUser(raw)) {
  throw new Error("Invalid user payload");
}

const user: User = raw;
~~~

`isUser` must check structure and values against the contract. A schema validator can be used to avoid rewriting repetitive logic.

### 18.2. Casts and raw types weaken the type system

In Java, raw types or unchecked casts strip the compiler's ability to check generics. Warnings should not be ignored without reason and safeguards.

If data is untrusted, conversions should go through validation or checked parsing.

### 18.3. Overly permissive schemas let errors slip through

Schemas allowing additional properties or checking only basic types can miss typos and cross-field relationships. Balance extensibility with strictness.

You can allow extensions inside a dedicated namespace while rejecting unknown fields in core configuration sections.

### 18.4. Stale validation does not guarantee conditions still hold

For example, an application checks that inventory has 1 item left and waits a few seconds before placing the order. Another request may buy that item first.

Pre-checks do not replace atomic updates, transactions, optimistic locking, or reservation mechanisms. Conditions can change between check time and use time (time-of-check to time-of-use).

## 19. Designing validation at data boundaries

An application can organize checks into multiple steps:

| Step | Goal | Example |
|---|---|---|
| Parse | Turn bytes/text into structure | JSON parser |
| Shape validation | Fields and basic types | `required`, `string`, `integer` |
| Normalization | Standardize format | `trim`, canonical ID, timezone |
| Domain validation | Business rules | `quantity > 0`, allowed states |
| Authorization | Is caller permitted? | Actor may cancel order |
| Consistency check | Does state still hold at commit? | Inventory, version, unique key |
| Execution/result | Did action succeed? | DB commit, API response |

Not every step needs to live in a single function. Place each in the layer with sufficient context and decision authority.

### 19.1. Parsing should not silently coerce invalid data

If a parser silently coerces string `"12"` to number `12`, decide whether that is accepted semantics or surprising coercion. For strict API contracts, reject the wrong type rather than converting silently.

### 19.2. Normalize before comparing

Emails, identifiers, currencies, and dates can have multiple representations. Validation should specify which normalizations are permitted and where.

For example, datetimes need explicit timezones; monetary amounts need currencies; identifiers may need canonical casing. Do not merely check string type and assume meaning is valid.

### 19.3. Avoid duplicate validation with conflicting semantics

If the controller, application, and domain all check the same condition using different rules, users may receive inconsistent errors.

You can validate early at boundaries for good feedback, while the domain still protects invariants. Best practice separates:
- Boundary validation: input data has valid shape and is convertible.
- Domain invariants: business state is always valid.
- Infrastructure constraints: database or external systems protect final consistency.

## 20. Testing error detection timing

Testing does not only verify whether an input is valid or invalid; it also confirms errors occur at the right layer.

### 20.1. Compile-time tests

In static languages, add compile tests or negative compilation tests to verify invalidly typed source is rejected.

For example, ensure the compiler rejects:

~~~java
int quantity = "3";
~~~

Some test frameworks can compile dedicated fixtures and assert expected diagnostics.

### 20.2. Static checker tests

For Python/TypeScript, run the type checker in CI and treat type errors as build failures per project policy.

Review strictness settings, ignored-file configs, and type stubs to avoid a false sense of full coverage when parts of code are excluded.

### 20.3. Schema tests

Create fixture sets:

- Valid payloads.
- Missing required fields.
- Wrong types.
- Out-of-range values.
- Unknown fields.
- Null/empty values.
- Invalid cross-field relationships.
- Old/new schema versions.

Verify the validator reports the right paths and reasons.

### 20.4. Domain rule tests

Test invariants across all object creation or mutation paths. Do not test only controllers, because the domain may be invoked from batches, messages, or tests.

### 20.5. Runtime integration tests

Use integration tests to verify things static checkers cannot know:

- Database constraints.
- Access permissions.
- External APIs.
- Quotas and resource availability.
- Transactions/concurrency.
- Reconciliation and observed state.

### 20.6. Testing errors at the right layer

For example:

| Invalid input | Expectation |
|---|---|
| Wrongly typed Java source | Compile failure |
| Malformed JSON syntax | Parse failure |
| JSON missing required field | Schema validation failure |
| Empty order | Domain rule violation |
| Insufficient user permissions | Authorization failure |
| Database unavailable | Infrastructure/runtime failure |
| Conflicting constraints | Solver returns unsatisfiable |
| Solver runs out of time | Timeout/unknown, not treated as unsat |

## 21. Comparing check timing across declarative models

| Model | Contract checked | Typical timing | Remaining potential errors |
|---|---|---|---|
| Java static typing | Expression, method, generic types | Compile time | Null, domain rules, environment |
| Python dynamic typing | Ability to perform operation on object | Runtime | Untaken branches, unvalidated inputs |
| Python + type checker | Declared type contracts | CI/editor before runtime | Missing type hints, external data |
| SQL | Grammar, name/type resolution, constraints | Parse/prepare and on write/read | Empty results, locks, permissions, runtime |
| Java Stream | Pipeline types | Compile time; lambdas evaluated at terminal op | Runtime values, exceptions in lambdas |
| JSON Schema | Shape, type, range, required | When validator is called | Domain/external state |
| Constraint solver | Structure, types, satisfiability | Model build and solve | Timeouts, changing environment |
| Desired state | Schema, policy, convergence ability | Admission and reconciliation | Insufficient resources, unready dependencies |

There is no single moment at which an entire specification is proven valid. Systems usually combine multiple checking layers with distinct goals.

## 22. Workflow for choosing typing and validation timing

1. **Define the contract.** What structure, operations, and business rules must be guaranteed?
2. **Choose typing rigor.** Use static types for logic with stable structure; use dynamic types or flexible regions where structures vary.
3. **Describe boundary schemas.** Define required fields, types, ranges, nullability, and unknown-field policies.
4. **Check early what can be known.** Parse, resolve names, type-check, and run static analysis in build/CI.
5. **Protect invariants in the domain.** Do not rely solely on DTOs or external schemas.
6. **Check authoritative data at decision time.** Permissions, inventory, versions, and quotas must be verified on the server or system owning the data.
7. **Distinguish errors from unknown states.** Unsatisfiable differs from timeout; invalid differs from pending; unavailable differs from forbidden.
8. **Produce contextual diagnostics.** Report location, expected/actual, rule, and how to fix.
9. **Test every layer.** Compile, static checker, schema, domain, integration, and end-to-end.
10. **Put checks in CI/deployment.** Configs, schemas, and DSLs should be validated before application whenever possible.

## 23. Key takeaways

Static typing and dynamic typing differ primarily in how and when types are checked. Static typing typically catches compatibility errors before execution; dynamic typing typically determines operation validity on values at runtime. Type inference does not make a static type system dynamic, and type hints in a dynamic language do not guarantee runtime validation.

A specification can fail at many layers: syntax, names, types, schemas, domain rules, constraints, or environmental conditions. SQL, Java Streams, logic solvers, configuration DSLs, and desired-state controllers each have their own checking times. Early checks reduce costs, yet can only verify what sufficient information exists for.

**Check each contract at the earliest time when data and context are sufficiently reliable.** Use static checks to block statically knowable bugs, schema and domain validation to guard data, and runtime checks to confirm actual state and resources.
