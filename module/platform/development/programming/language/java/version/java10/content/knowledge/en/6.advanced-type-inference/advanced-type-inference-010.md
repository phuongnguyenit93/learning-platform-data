# Java 10 – Boundaries Between Local-Variable Inference and Public API Contracts

> **Topic:** Java 10 → Advanced Type Inference → Boundaries Between Local-Variable Inference and Public API Contracts. This lesson uses rules still valid in Java 17+ and modern JDKs. Local-variable type inference with `var` started in Java 10 (JEP 286). The `var` syntax for lambda parameters was added in Java 11 (JEP 323); `record` and `Stream.toList()` in the complete example have been available since Java 16. These milestones help accurately distinguish Java 10 features from modern conveniences.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why `var` shortens **local variable declarations** yet cannot replace return types or parameter types in public API signatures.
2. Distinguish the **inferred type of a variable inside a method** from the **type contract seen by callers** through `public` interfaces/classes/methods.
3. Design resilient public APIs using explicit types such as `List<UserView>`, `Optional<UserView>`, interfaces, generic type parameters, exceptions, and data contracts.
4. Recognize cases where `var` unintentionally infers a concrete implementation type or an overly broad generic type, thereby affecting overload resolution and refactoring ability.
5. Clearly handle the limits of `var` with lambdas/method references, `null`, diamond (`<>`), empty collections, and generic factories.
6. Distinguish type contracts from additional guarantees such as collection mutability, nullability, ordering, ownership, and thread safety.
7. Compile and run a Java 17+ program using a stable public API while the implementation freely uses `var`.

## 2. Concept: Inference Is a Convenience at the **Variable Declaration Site**, While an API Contract Is a Promise to Callers

Consider two snippets:

~~~java
var users = repository.findAll();             // local variable
public List<UserView> findAll() { /* ... */ } // API signature
~~~

- `var users = ...`: the compiler computes the static type of the **initializer expression** and uses it for the `users` variable. The type only needs to be determined within that declaration scope.
- `public List<UserView> findAll()`: the public signature tells **all callers** that the method returns a `List<UserView>`. This contract is used to compile code in other modules, generate API documentation, check overrides, and evaluate compatibility across library versions.
- Inside the body of `findAll`, the implementation can still use `var` for temporary variables. How temporary variables are written does not alter the public return type.

Since Java 10, declarations:

~~~java
var size = 10;            // int
var names = List.of("An"); // List<String>
~~~

are checked **statically at compile time**. Afterward `size` cannot become `String` merely because of another assignment. Nor does `var` carry an "arbitrary" type like in JavaScript.

**Principle:** Use `var` to reduce type repetition where the inferred type is obvious and readers can inspect the initializer. Use explicit type names to express interaction boundaries between methods, classes, packages, and modules.

## 3. Where `var` Can and Cannot Be Used

### 3.1. Allowed in local variable declarations with initializers

~~~java
void process() {
    var attempts = 3;                           // int
    var label = "ready";                        // String
    var queue = new java.util.ArrayList<String>(); // ArrayList<String>
    for (var item : queue) {                    // String
        System.out.println(item);
    }
}
~~~

Java 10 supports `var` for local variables in blocks, `for` loop variables, enhanced `for` loops, and resources in `try-with-resources`. Variables still follow normal scope, definite assignment, and static type-checking rules.

~~~java
try (var reader = new java.io.StringReader("abc")) {
    System.out.println(reader.read()); // 97, UTF-16 code unit of 'a'
}
~~~

`var` requires an initializer to infer a type and rejects a bare `null` literal initializer:

~~~java
// var x;             // error: missing initializer
// var x = null;      // error: cannot infer type
String x = null;      // valid syntax; null must be handled when used
~~~

### 3.2. Cannot use `var` as a type in **public method/field/constructor parameter signatures**

The commented lines are examples that **do not compile** if uncommented:

~~~java
class CatalogApi {
    // public var findAll() { return java.util.List.of(); } // INVALID: return type
    // public void save(var name) { }                        // INVALID: method parameter
    // public var names = java.util.List.of();              // INVALID: field

    public java.util.List<String> findAll() { // VALID
        var result = java.util.List.<String>of();
        return result;
    }

    public void save(String name) {           // VALID
        var normalized = name.trim();
        System.out.println(normalized);
    }
}
~~~

This also holds for `private` methods: `var` is not a regular method return type or parameter type, regardless of visibility level. Likewise, do not arbitrarily use `var` as a type argument or field element type as if it were a real type name.

### 3.3. Exception to know: `var` in lambdas since Java 11

Java 11 allows writing:

~~~java
java.util.function.BiFunction<Integer, Integer, Integer> add =
        (var a, var b) -> a + b;
~~~

The types of `a` and `b` still come from the **target type** `BiFunction<Integer,Integer,Integer>`; this is a lambda expression, not a `public` method signature. Do not mix `(var a, int b)` or `(var a, b)` in the same lambda parameter list.

Java 10 itself did not yet have `var` syntax for lambda parameters, so this example is extended knowledge for modern Java. Distinguish this usage to avoid the inaccurate claim that "`var` may only be written before local variables and never appears before parameters."

## 4. Public APIs Need Explicit Types Because External Code Depends on the Contract

Suppose you build a user-reading module:

~~~java
public interface UserReader {
    List<UserView> findAll();
    Optional<UserView> findById(String id);
}
~~~

From this signature, callers know **before running the program**:

- `findAll()` returns `List<UserView>`; elements must conform to the `UserView` type.
- `findById(String id)` accepts a `String` and returns `Optional<UserView>`, expressing the not-found case via `Optional.empty()`.
- Callers do not need to know whether the implementation uses `ArrayList`, a database query, an HTTP client, or an in-memory cache.
- The compiler has sufficient information for method references, generic calls, and overload resolution.

When external code writes:

~~~java
var users = reader.findAll(); // still List<UserView>
~~~

The caller's `var` infers from the **published return type** of `UserReader.findAll()`. It does not inspect the implementing method body and does not automatically turn `List<UserView>` into `ArrayList<UserView>` based on the actual object.

This is the crucial boundary: **the implementation owns internal decisions; the API owns promises to callers**. Changing how the implementation constructs the list does not force callers to modify code if the signature and behavioral contract are preserved.

### 4.1. Types in APIs also support JavaDoc, IDEs, reflection, and tooling

A public signature `List<UserView> findAll()` can be clearly presented by documentation tools/IDEs, enables compile-time IDE checks when callers invoke the method, and is described in class files via method metadata. Generic type arguments are recorded in signature info, yet **type erasure** means you cannot assume `List<UserView>` retains full type arguments in every runtime check.

By contrast, `var` is a **local source-code** convenience; it does not add a dynamic API kind and does not replace designing public declarations. Local variables may appear in debug info depending on compilation flags, yet they do not form signatures that other modules call.

## 5. Do Not Let `var` Accidentally Lock Code into an Implementation Type

### 5.1. Same initializer, yet variable types can differ

~~~java
var concrete = new java.util.ArrayList<String>();
java.util.List<String> abstraction = new java.util.ArrayList<>();
~~~

- `concrete` has static type `ArrayList<String>` because `var` takes the initializer's type.
- `abstraction` has static type `List<String>` because the type is declared on the left-hand side.
- Both variables currently point to `ArrayList` objects, yet **the visible method set and overload selection** may differ.

Illustrative example (two overloads in the same class):

~~~java
static String inspect(java.util.Collection<String> x) { return "Collection"; }
static String inspect(java.util.ArrayList<String> x) { return "ArrayList"; }

// var concrete = new ArrayList<String>();
// List<String> abstraction = new ArrayList<>();
System.out.println(inspect(concrete));    // ArrayList
System.out.println(inspect(abstraction)); // Collection
~~~

The overload is selected **at compile time** according to the **static type of the argument expression**. In the example, the variable declared as `List<String>` only matches the overload taking `Collection<String>` directly; the compiler does not choose the `ArrayList<String>` overload by guessing the runtime type.

Therefore, when using `var` with a concrete class constructor, switching the initializer to a different implementation may force edits at sites using concrete-specific methods or change which overload gets selected. Consider an interface type when the intent is to depend solely on the interface contract.

### 5.2. Situations where an explicit type should be used

~~~java
List<String> names = new ArrayList<>();           // interface-based contract
Map<String, Integer> counts = new HashMap<>();    // explicit key/value contract
Collection<UserView> users = loadUserViews();      // only Collection operations needed
~~~

Explicit types are especially useful across long logic boundaries, for code that needs to swap implementations without affecting callers, or when variable names/initializers do not reveal enough meaning. `var` is not bad; the issue is choosing it where type intent becomes obscured.

### 5.3. `var` remains useful with methods that already have good signatures

~~~java
var response = client.fetchUsers();     // type from return type of fetchUsers()
var users = response.users();           // type from return type of users()
var count = users.size();               // int
~~~

When methods already have clear APIs and variable names are meaningful, `var` keeps code concise and readable. Check the method's return contract rather than merely guessing from method names or runtime value shapes.

## 6. Generic Type Inference: Explicitly Typed APIs Protect Both Callers and Local Code

### 6.1. Diamond with `var` can unexpectedly infer `Object`

~~~java
var values = new ArrayList<>(); // ArrayList<Object>
values.add("An");
values.add(42);                 // compiles: Integer is an Object
~~~

When `new ArrayList<>()` receives neither a target type nor a constructor argument carrying element type info, the instance's generic type is typically inferred as `Object`. Subsequent `add` statements **do not re-infer** the generic type.

If the intent is a list of Strings, write:

~~~java
List<String> names = new ArrayList<>(); // left-hand side acts as target type
var names2 = new ArrayList<String>();  // constructor explicitly states type argument
~~~

### 6.2. Empty generic factories also need a target type or type witness

~~~java
var unknown = List.of();                 // List<Object>
List<String> names = List.of();          // List<String> thanks to target type
var names2 = List.<String>of();          // List<String> thanks to type witness
~~~

Putting `var` before an empty `List.of()` can lose domain information. Meanwhile, an API signature:

~~~java
public List<String> emptyNames() {
    return List.of(); // target type in return context is List<String>
}
~~~

remains clear and valid. Callers writing `var result = emptyNames();` get type `List<String>` from the method signature, even though runtime returns an empty list.

Remember that generic types and mutability are two separate things: `List.<String>of()` has `String` element type yet disallows structural modification; `new ArrayList<String>()` both has `String` type and allows adding/removing elements.

### 6.3. Public generic APIs and call-site inference are two separate layers

~~~java
public static <T> List<T> snapshot(Collection<? extends T> source) {
    return List.copyOf(source);
}
~~~

The signature `<T> List<T> snapshot(Collection<? extends T> source)` publishes the **type relationship** between parameter and result to every caller. When calling:

~~~java
List<String> names = List.of("An");
var snapshot = snapshot(names); // List<String>
~~~

the compiler infers the type argument `T` of the generic method from the argument `names`, and then `var` takes the type of the **method call expression**. These are two related mechanisms at different sites: generic method type inference happens at the API call; local-variable inference happens at the variable declaration.

APIs use explicit generic type parameters to preserve type safety. Do not replace a generic method with `List<Object>` merely for implementation convenience: `List<Object>` and `List<String>` are invariant parameterized types under subtyping and are not directly interchangeable.

## 7. Method References and Lambdas Need a Target Type Contract

For a standalone lambda or method reference, the compiler usually requires a functional interface as the target type:

~~~java
// var formatter = text -> text.trim(); // error: lambda lacks target type
// var cleaner = String::trim;           // error: method reference lacks target type

java.util.function.Function<String, String> cleaner = String::trim;
var normalized = cleaner.apply("  ready  "); // String
~~~

There is no generic "lambda" type for `var` to infer automatically as from a constructor. If using `var` is truly needed, you can supply a target type with a cast:

~~~java
var cleaner = (java.util.function.Function<String, String>) String::trim;
~~~

However, an explicit type on the left is usually more readable in this case. Any public API that **accepts a callback** should also explicitly declare a functional interface:

~~~java
public void mapNames(java.util.function.Function<String, String> transform) {
    // ...
}
~~~

Callers can pass a lambda whose parameters are inferred from `Function<String,String>`. This is **lambda target typing**, not putting `var` into a public method parameter.

## 8. Public Return Types Differ from Behavioral Contracts: Mutability, Null, and Ownership

### 8.1. `List<T>` does not automatically promise an immutable list

Two implementations of the same signature `public List<String> names()`:

~~~java
public List<String> namesA() {
    return new ArrayList<>(List.of("An")); // caller can modify returned list
}
public List<String> namesB() {
    return List.of("An");                 // caller cannot modify structure
}
~~~

The explicit return type `List<String>` does **not** by itself guarantee whether the list is modifiable, whether it is synchronized, or whether modifying the list affects the underlying data store. Those belong to the behavioral contract that must be designed/documented and tested.

If an API wants to return an unmodifiable snapshot, it can choose:

~~~java
public List<UserView> findAll() {
    var rows = readCurrentRows();  // assumed to return List<UserView>
    return List.copyOf(rows);      // structure unmodifiable via List API
}
~~~

`List.copyOf` has existed since Java 10 and remains widely used. It prevents changes to **collection structure** and, for a mutable source, does not reflect additions/removals to the source after copying. However, it **does not deep-copy** element objects. For a deeply immutable data snapshot, elements themselves must also be immutable or defensively copied.

### 8.2. `Optional<T>` expresses potential absence better than arbitrary null conventions

~~~java
public Optional<UserView> findById(String id);
~~~

Callers know how to handle presence/absence of a value without assuming the object is always non-null. Yet `Optional<UserView>` does **not automatically** validate `id`, guarantee thread safety, or describe all possible I/O/business errors. The API contract must additionally specify exceptions, validity conditions, and error semantics when they matter.

If business data permits `null` in a public method returning `UserView`, specify/annotate nullability per project standards. An ordinary Java `UserView` type does not mean "strictly non-null" as in some other type systems. Using `var` at the call site does not infer nullability either.

### 8.3. Aspects a public API contract may need to state beyond types

| Component | Example | Reason |
| --- | --- | --- |
| Types and generics | `List<UserView>`, `Optional<UserView>` | Callers know what types elements/results have |
| Mutability/ownership | Returns snapshot or view; whether callers may mutate | Prevents unintended data modification |
| Nullability | Whether null is accepted/returned; rules for empty data | Prevents runtime errors and ambiguity |
| Ordering | Criteria by which results are sorted | Callers do not rely on arbitrary ordering |
| Exceptions | `IllegalArgumentException`, `IOException`, or domain errors | Callers know how to handle failures |
| Thread safety | Whether concurrent calls are allowed | Prevents race conditions on state |
| Versioning/compatibility | Whether types and semantics are preserved on upgrade | Prevents breaking compiled/deployed clients |

`var` does not replace any contract item in the table above. Choosing public types and documentation is an API design decision; choosing `var` is a local decision about clarity and syntactic repetition.

## 9. Complete Java 17+ Example: Using `var` Inside the Implementation While Keeping the API Explicitly Typed

Save the code below in **`ApiBoundaryDemo.java`**. The example includes a public interface `UserReader`, a DTO `record UserView` (Java 16+), an implementation with an internal mutable list, an API returning snapshots via `List.copyOf` (Java 10), and a caller using `var` to receive types from public signatures.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.function.Function;

public class ApiBoundaryDemo {
    public record UserView(String id, String name) {}

    public interface UserReader {
        List<UserView> findAll();
        Optional<UserView> findById(String id);
    }

    private static final class InMemoryUserReader implements UserReader {
        private final List<UserView> data = new ArrayList<>(
                List.of(new UserView("u1", "An"),
                        new UserView("u2", "Binh")));

        @Override
        public List<UserView> findAll() {
            var snapshot = List.copyOf(data);
            return snapshot;
        }

        @Override
        public Optional<UserView> findById(String id) {
            return data.stream().filter(user -> user.id().equals(id)).findFirst();
        }

        void addUser(UserView user) {
            data.add(user);
        }
    }

    public static List<String> displayNames(UserReader reader) {
        var users = reader.findAll();
        var labels = users.stream().map(UserView::name).toList();
        return labels;
    }

    private static String inspect(Collection<String> value) {
        return "Collection";
    }

    private static String inspect(ArrayList<String> value) {
        return "ArrayList";
    }

    private static void acceptStrings(List<String> values) {
        System.out.println("typed empty: " + values.size());
    }

    public static void main(String[] args) {
        var implementation = new InMemoryUserReader();
        UserReader api = implementation;

        var snapshot = api.findAll();
        System.out.println("snapshot: " + snapshot);
        System.out.println("names: " + displayNames(api));
        System.out.println("found: " +
                api.findById("u1").map(UserView::name).orElse("missing"));
        System.out.println("missing: " + api.findById("unknown").isEmpty());

        implementation.addUser(new UserView("u3", "Chi"));
        System.out.println("old snapshot size: " + snapshot.size());
        System.out.println("fresh result size: " + api.findAll().size());

        var concrete = new ArrayList<String>();
        List<String> abstractView = new ArrayList<>();
        System.out.println("overloads: " +
                inspect(concrete) + "/" + inspect(abstractView));

        var empty = List.of();
        List<Object> broad = empty;
        var typedEmpty = List.<String>of();
        acceptStrings(typedEmpty);
        System.out.println("broad empty: " + broad.size());

        Function<String, String> cleaner = String::trim;
        var cleaned = cleaner.apply("  ready  ");
        System.out.println("cleaned: " + cleaned);
    }
}
~~~

Run from the directory containing the file:

~~~bash
javac --release 17 ApiBoundaryDemo.java
java ApiBoundaryDemo
~~~

**Exact stdout** when compiled and run on a modern JDK:

~~~text
snapshot: [UserView[id=u1, name=An], UserView[id=u2, name=Binh]]
names: [An, Binh]
found: An
missing: true
old snapshot size: 2
fresh result size: 3
overloads: ArrayList/Collection
typed empty: 0
broad empty: 0
cleaned: ready
~~~

### 9.1. Detailed program analysis

1. `UserReader` publishes `List<UserView> findAll()` and `Optional<UserView> findById(String id)`. Callers only need the interface to compile; `InMemoryUserReader` is an **internal** implementation choice.
2. Inside `findAll`, `var snapshot = List.copyOf(data)` has type `List<UserView>` because `data` already has a generic type. Using `var` does not turn the public return type into an ambiguous type.
3. `var snapshot = api.findAll()` at the caller also has type `List<UserView>` due to `UserReader`'s signature. The caller does not see the `ArrayList` implementation detail from the method body.
4. After `implementation.addUser(...)`, the old snapshot still has two elements, while the fresh `api.findAll()` has three. This is a snapshot contract **actively created by the implementation**, not an automatic feature of `var` or `List<T>`.
5. `displayNames` publishes `List<String>`, while `var users` and `var labels` are local details. `Stream.toList()` (Java 16+) produces a resulting list that disallows structural modification.
6. `inspect(concrete)` selects the `ArrayList` overload due to the static type of `concrete`; `inspect(abstractView)` selects the `Collection` overload because the variable is declared as `List<String>`.
7. An empty `List.of()` under `var` is inferred as `List<Object>`, demonstrated by assigning to `List<Object> broad`. `List.<String>of()` preserves `String` via a type witness and can be passed to `acceptStrings(List<String>)`.
8. `Function<String,String> cleaner` supplies the target type for method reference `String::trim`. The resulting variable `cleaned` is a suitable place to use `var`.

### 9.2. Limitations of the example

`record UserView(String id, String name)` contains two `String`s which are immutable; here `List.copyOf` produces an appropriate snapshot. If a DTO contains a mutable list/array, `record` does not deep-freeze that component automatically. The `InMemoryUserReader` implementation uses an unsynchronized `ArrayList`; the program is a **single-threaded** example and does not prove the repository can be called concurrently safely. Production APIs must specify concurrency and protect data accordingly.

## 10. Boundaries to Consider When Upgrading Libraries or Swapping Implementations

### 10.1. Changing a local `var` is usually not a public signature change

Suppose you keep:

~~~java
public List<String> names() {
    var result = new ArrayList<String>();
    result.add("An");
    return List.copyOf(result);
}
~~~

You can change internal code to fetch data from a cache, database, or stream, as long as it still satisfies `List<String>` and the API's behavioral promises. Callers do not need to know whether the internals use `var` or `List<String>`. Still, because the static type of a `var` variable depends on its initializer, changing the initializer can still cause **compile errors or change selected overloads inside the implementation**; implementation tests must be re-run.

### 10.2. Changing a type in a public signature is a compatibility decision

Consider a published API:

~~~java
public List<String> names();
~~~

If changed to:

~~~java
public ArrayList<String> names();
~~~

this is a change to the **declared return type**, even if the implementation already returned an `ArrayList` before. Changing the return type can affect source compatibility, overrides, and even binary linkage of already-compiled clients, depending on the kind of change and how the library is distributed. Do not change public signatures just to "match the type `var` inferred internally."

In particular:

- JVM method descriptors contain erased parameter and return types. Changing the return type from `List` to `ArrayList` alters the descriptor and can prevent already-compiled clients from finding the method they expect (e.g. `NoSuchMethodError`) unless appropriate compatibility layers are built/retained.
- Changing generic type arguments, such as `List<String>` to `List<Object>`, may not change the erased descriptor yet still causes compile-time errors for **source clients** or breaks the type contract callers depend on.
- Adding overloads, changing parameters, renaming methods, switching checked exceptions, or altering semantics can also impact clients even when unrelated to `var`.

When maintaining a library, evaluate public API changes separately from implementation changes. You can use API/binary compatibility comparison tools and run real client tests against the new version; `var` provides no "compatibility insurance."

### 10.3. Choosing an interface or concrete return type

In application APIs in general, a return type such as `List<UserView>` or `Collection<UserView>` usually allows swapping implementations more smoothly than a concrete type `ArrayList<UserView>`. However, there is no absolute rule forcing every API to return an interface: sometimes a concrete class itself is the meaningful contract (for example, a specialized immutable value type). The decision must be based on capabilities callers need and API evolution, not on using `var` in the body.

### 10.4. Hiding implementation does not mean hiding all behavioral details

If an API returns `List<T>`, callers can still inspect the object at runtime, yet should not be forced to depend on an uncontracted implementation type. Returning an internal concrete mutable list can accidentally expose state; returning an appropriate wrapper or copy protects data ownership. Contracts regarding error handling, null, sort order, and concurrency still must be designed whether internal code uses `var` or explicit types.

## 11. Advanced Pitfalls to Avoid

| Pitfall | What actually happens | How to handle it |
| --- | --- | --- |
| "`var` automatically picks the best type for future APIs" | Inference relies solely on the initializer at the declaration site | Write explicit types at public boundaries, especially generics |
| "A method returning `var` will infer from `return`" | Java does not allow `var` as a method return type | Declare `List<UserView>`, `Optional<UserView>`, `String`… |
| "Public parameters can use `var` like lambdas" | Method/constructor parameters need types; lambda `var` is only Java 11+ expression syntax | Distinguish lambda target typing from method signatures |
| "`var x = new ArrayList<>()` suffices to prove List<String>" | No target type or type argument; infers `ArrayList<Object>` | `List<String> x = new ArrayList<>()` or `var x = new ArrayList<String>()` |
| "`var x = List.of()` knows the String domain automatically" | Empty generic factory typically infers `List<Object>` | `List<String> x = List.of()` or `var x = List.<String>of()` |
| "`var` does not change which overload is called" | Inferred static type can be a concrete implementation, affecting overload resolution | When an interface contract is needed, declare the interface right on the variable |
| "`var action = x -> ...` can infer on its own" | Lambdas require a functional interface as target type | `Function<String,String> action = ...` |
| "`List<T>` guarantees unmodifiability" | Generic type only specifies element type, not mutability | Publish semantics and return an appropriate copy/view |
| "With `final` or `record`, the object is deeply immutable" | `final` locks field reassignment; records are shallowly immutable | Use defensive copies and immutable elements when needed |
| "Changing a public return type is a harmless internal refactor" | Can break source/binary compatibility | Preserve signatures or prepare migration/versioning |
| "`var` infers non-null, thread-safe, ordered" | Those properties are not inferred by `var` | Test/document separate guarantees |

### 11.1. Example of `var` with an anonymous class: even more reason to hold the boundary

Some initializer expression types can be anonymous classes with members not present in the parent interface:

~~~java
var local = new Object() {
    String label() { return "internal"; }
};
System.out.println(local.label()); // internal
~~~

Since Java 10, `var` can preserve an anonymous class type in a local scope, allowing calls to members added by the anonymous class in appropriate situations. Yet this anonymous type cannot be used as a public return type declared with `var`. Relying on internal members invisible to external callers makes code hard to evolve into a stable API.

For public APIs, define a named interface/record/class with an explicit signature. This snippet only illustrates **internal syntax**, not a recommendation to expand the surface area of code depending on anonymous types.

### 11.2. Why you must not "read inference" from runtime objects

~~~java
List<String> apiView = new ArrayList<>();
var same = apiView; // static type is List<String>
~~~

`same.getClass()` may reflect `ArrayList` at runtime, yet `same` still has **static type `List<String>`**. Overload selection, method availability checks, and generic safety are performed using static types. Do not use `getClass()` to guess erased generic signatures or to substitute for compiler checking.

## 12. Checklist for Designing and Reviewing APIs That Use `var`

Before merging a PR or releasing a library, check sequentially:

1. **Public surface:** Do all public/protected methods, constructor parameters, interface contracts, and necessary fields use explicit types matching domain meaning?
2. **Generic precision:** Do `<T>` type arguments, wildcards, and `<T extends ...>` type parameters express the constraints callers need? Did `Object`/raw types accidentally appear due to `var` and empty factories?
3. **Implementation independence:** Are return types and parameter types unnecessarily coupled to a concrete implementation?
4. **Target typing:** Do lambdas/method references have a definite functional interface? Do generic methods have sufficient info from arguments or target context?
5. **Overload stability:** Could any method call switch overloads merely because a `var` variable's initializer changed?
6. **Null and errors:** Does the API specify null inputs, empty outputs, unchecked/checked exceptions, validation, and failure modes?
7. **Collections:** Does the API return a mutable list, live view, or snapshot? May callers modify it? Are inner elements mutable?
8. **Thread safety:** Is mutable state synchronized or confined in scope? `var` and `final` do not automatically create thread safety.
9. **Compatibility:** Were any published signatures changed? If so, have source/binary compatibility, versioning, and caller migration paths been assessed?
10. **Tests:** Have module builds/tests run and representative call sites been checked; is there documentation/JavaDoc for externally relevant behavior?

### 12.1. Useful practical conventions

- At **module/API boundaries**, prefer explicit types speaking the domain language.
- In **local implementations**, use `var` when the right-hand side's type is obvious and the variable name is meaningful.
- When initializing empty generics, clarify type arguments via the left-hand side or constructor/type witness.
- Neither mandate `var` for every local variable nor forbid `var` altogether; the goal is readability and low change risk.
- When wanting to change an API, deliberately adjust the contract and run compatibility tests rather than letting a shorter-looking `var` dictate it.

## 13. Self-Check Exercises with Answers

**Exercise 1.** Is the following API valid, and why?

~~~java
// public var listUsers() { return List.of("An"); }
~~~

**Answer:** No. `var` cannot be used as a method return type. Use `public List<String> listUsers() { return List.of("An"); }` (with `import java.util.List;`) to publish the contract.

**Exercise 2.** At the caller:

~~~java
List<String> loadNames() { return List.of(); }
// In the same class / another method:
var names = loadNames();
~~~

**Answer:** `names` is `List<String>`. The method signature supplies the type, even though runtime returns an empty list.

**Exercise 3.** What differs between `var a = new ArrayList<String>();` and `List<String> b = new ArrayList<>();`?

**Answer:** `a` has static type `ArrayList<String>`, while `b` has static type `List<String>`. They may hold instances of the same implementation, yet overload selection and methods visible through the variable differ.

**Exercise 4.** Can `var xs = new ArrayList<>(); xs.add("A");` be passed directly to `save(List<String>)`?

**Answer:** No. `xs` infers `ArrayList<Object>` without a target type or constructor argument; `add` does not alter the inferred element type. Choose `List<String> xs = new ArrayList<>();` or `var xs = new ArrayList<String>();`.

**Exercise 5.** Why does `var mapper = (String value) -> value.trim();` fail to compile?

**Answer:** A standalone lambda needs a functional interface as target type. Write `Function<String,String> mapper = value -> value.trim();`. Explicitly typing the lambda parameter does not replace the target type of the lambda expression as a whole.

**Exercise 6.** Does `List<UserView> findAll()` automatically promise to return an unmodifiable result?

**Answer:** No. The signature guarantees the element type, while mutability/view/snapshot must be specified separately. If an unmodifiable snapshot is desired, one way is to return `List.copyOf(source)` and document the contract clearly.

**Exercise 7.** An implementation switches from `ArrayList` to `LinkedList` while keeping `public List<String> names()` and the published behavior. Must callers change?

**Answer:** Typically no, if callers adhere to the contract and do not depend on implementation details. However, internal implementation code using `var` may need updates because types are inferred from initializers; tests must still be run.

**Exercise 8.** Why is changing `public List<String> names()` to `public ArrayList<String> names()` not merely a local variable edit?

**Answer:** That is a public signature change. Clients can be affected at compile time, in overrides, or in binary linkage; compatibility must be evaluated before release.

**Exercise 9.** How do `var empty = List.of();` and `List<String> empty2 = List.of();` differ?

**Answer:** `empty` infers `List<Object>` because the empty generic factory lacks a target type; `empty2` is `List<String>` from the explicit declaration. Neither allows structural modification.

**Exercise 10.** Does `var result = api.findAll();` infer the actual type because the internal implementation returns `ArrayList`?

**Answer:** No. `result` infers from the **declared return type** of the called method, such as `List<UserView>`; not from the runtime class of the object or variable names.

**Exercise 11.** Is `var fn = String::trim;` valid? What is a clear alternative?

**Answer:** No, the method reference lacks a target type. Use `Function<String,String> fn = String::trim;`.

**Exercise 12.** After using `final var result = repository.load();`, does the returned list automatically become immutable/thread-safe?

**Answer:** Not yet. `final` only prevents reassigning the variable and `var` only infers the type, whereas collection state and thread safety belong to the contract/implementation.

**Exercise 13.** Given `var local = new Object() { String label() { return "x"; } };`, can `local.label()` be called inside the method? Can `public var create()` be declared to return that type?

**Answer:** In this situation calling `local.label()` is valid thanks to the anonymous class type preserved by local inference; `public var create()` remains invalid. To expose functionality publicly, define a named interface/class and an explicit return type.

**Exercise 14.** Does `var` for lambda parameters belong to Java 10?

**Answer:** No. Local-variable inference started in Java 10; the syntax `(var x, var y) -> ...` was added in Java 11 and still applies in modern Java. It does not permit `var` as a public method parameter type.

## 14. Authoritative References

1. [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286): scope of `var`, Java 10 limits, and rules for inferring types from initializers.
2. [OpenJDK – Local Variable Type Inference Style Guidelines](https://openjdk.org/projects/amber/guides/lvti-style-guide): practices for using `var`, especially with diamonds, generic factories, and readability.
3. [OpenJDK – Local Variable Type Inference FAQ](https://openjdk.org/projects/amber/guides/lvti-faq): questions on `var`, subsequent assignments, public APIs, and advanced inference cases.
4. [JEP 323 – Local-Variable Syntax for Lambda Parameters](https://openjdk.org/jeps/323): added in Java 11, separate from regular method signatures.
5. [Java Language Specification – Local Variable Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-14.html#jls-14.4): local declaration rules and type determination.
6. [Java Language Specification – Method Declarations](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.4): how method signatures, parameters, and return types are declared.
7. [Java Language Specification – Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se26/html/jls-13.html): analyzing API evolution and impact on compiled programs.
8. [Dev.java – Type Inference](https://dev.java/learn/language/fp/generics/type-inference/): diamonds, generic methods, and target typing.
9. [Java SE API – List](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html): contracts of `List.of` and `List.copyOf`.

**Takeaway:** `var` is syntax to reduce repetition when declaring **local variables**, whereas a public API is a **long-term contract with callers**. Return types, parameters, generic constraints, and promises about mutability/null/concurrency still need to be clearly designed, published, and tested. Choose `var` inside implementations when it improves readability; keep public APIs independent of implementation details so the system can evolve safely.
