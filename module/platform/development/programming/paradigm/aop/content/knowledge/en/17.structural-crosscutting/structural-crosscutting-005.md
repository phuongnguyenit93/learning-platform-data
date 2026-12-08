# Changing Type Relationships and Impact on Client Code in AOP

## 1. From behavioral advice to structural crosscutting

**Aspect-Oriented Programming (AOP)** can not only add behavior before/after/around a **join point** using **advice**, but in some languages also has **structural crosscutting**: altering data-type structure or constraining relationships between types.

Supported capabilities, depending on the language and weaver, can include:

- **Inter-type method introduction:** adding a method to a type without editing the original declaring source.
- **Inter-type field introduction:** adding a field/state to a type.
- **Interface introduction:** making a class implement an additional interface/capability.
- **Parent declaration:** changing superclass/interface relationships within what the language permits.
- **Structural rules:** declaring constraints or reporting errors when structure violates rules.
- **Mixins/roles:** attaching a set of behaviors to an object or type under an explicit contract.

Conceptual example:

~~~text
Before structural weaving:
  Invoice implements DomainEntity

After structural weaving:
  Invoice implements DomainEntity, Auditable
~~~

If a weaver actually creates the class binary with the added interface before the JVM defines the class, **Invoice instances** of that class can be compatible with `Auditable` in the runtime type hierarchy. This can directly affect **`instanceof`, casts, assignments, method dispatch, reflection, generics, serialization, and pointcuts based on type hierarchy**.

The most important takeaway of this topic: **not every "introduction" modifies the original class**. Some mechanisms create a proxy or adapter implementing the additional interface; the inner target retains its original class. The two mechanisms have very different consequences for client code.

This lesson presents basic and advanced AOP at a general level; it does not assume every engine supports the same form of structural weaving.

## 2. Concepts to distinguish

| Term | Meaning |
|---|---|
| **Advice** | Additional code triggered at matching join points |
| **Pointcut** | Rule selecting join points |
| **Interception** | Intercepting or wrapping an operation at execution |
| **Structural crosscutting** | Altering or constraining type/member structure |
| **Inter-type declaration (ITD)** | Declaring a member or type relationship from an aspect onto a target type |
| **Declare parents** | A form of declaring parent/interface relationships in some AOP languages |
| **Introduction** | Adding a capability/member/interface |
| **Mixin** | Combining a role/behavior into an object or type |
| **Weaver** | Component combining aspects into the program |
| **Static type** | Type assigned by the compiler to an expression |
| **Runtime class** | Actual class of an object |
| **Subtype** | Relationship allowing one type to substitute for another in the type system |

**Interception does not automatically create a subtype.** Running logging advice before `Invoice.save` does not make `Invoice` implement `Auditable`. To give an object a new type relationship, there must be a **mechanism that changes type metadata or creates another object supporting that type**.

### 2.1. Interfaces differ from superclasses

Java supports a class extending one direct superclass and implementing multiple interfaces. Do not read "changing type relationships" as "allowing multiple class inheritance."

Certain structural changes may be impossible due to class hierarchy constraints, final/sealed declarations, conflicts, module accessibility, or bytecode verification.

## 3. Three models to sketch separately

### 3.1. Binary structural weaving

~~~text
Core class definition
        |
        v
Weaver adds interface/member declarations
        |
        v
Woven class binary
        |
        v
JVM loads class with new type structure
~~~

If successful, the same `Core` object can implement the new interface. Reflection on the woven `Core` class can see introduced members/interfaces per the generated binary format.

Verify that the **consumer compiler** has enough type information when compiling source that calls introduced methods, and that runtime uses a compatible woven binary. Already-loaded classes cannot have arbitrary interfaces swapped in the JVM.

### 3.2. Proxy/adapter creating another object

~~~text
Caller --> Adapter P implements Worker, Tagged
                       |
                       v
              Target T implements Worker
~~~

In this model:

- `P instanceof Tagged`: true.
- `T instanceof Tagged`: false.
- `P == T`: false if they are two separate allocations.
- `P.work` can delegate to `T.work` to produce the same result.
- Reflection on class `P` differs from class `T`.
- If the caller holds raw `T`, casting to `Tagged` can throw.

An adapter can add capabilities **at an API boundary**, rather than turning the original class into a new subtype.

### 3.3. Subclass-based proxy

A generated subclass can extend a concrete target type and implement additional interfaces. Proxy `P` can be `instanceof Core`, yet if a separate target `T` is kept for delegation, **`P` and `T` are still not the same reference**.

A final class cannot be subclassed under Java rules. A tool modifying binary directly before load has different constraints; do not apply subclassing rules to draw conclusions about all kinds of weaving.

### 3.4. Questions to verify the mechanism

- Does a class definition actually change hierarchy, or is a new wrapper created?
- Which object is handed to the caller, `P` or `T`?
- Which runtime `Class` implements the interface?
- Is there type weaving at compile time/load time?
- Is a loaded class instrumented within this scope?
- Must consumers be recompiled to see introduced APIs?
- Do direct target calls go through the new interception/role?

## 4. Interface introduction changes contract obligations

Example:

~~~java
interface Auditable {
    String auditId();
}
~~~

A target class that does not implement `Auditable`:

~~~java
final class Invoice {
    private final String id;
    Invoice(String id) { this.id = id; }
}
~~~

These are two illustrative snippets, not a standalone program.

If an AOP language genuinely adds `Auditable` to `Invoice`, **there must be a suitable implementation for `auditId`**, or the compiler/weaver must apply its valid rules for abstract/default methods.

An interface contract is not just a signature:

- Can `auditId` be null?
- Is it stable after saving the entity?
- Must it be unique within a domain?
- Is it allowed to throw in an unpersisted state?
- Is it thread-safe?
- Does it expose sensitive data?

An introduced method returning a constant string just to fill the signature can still break **behavioral subtyping** if the interface promises unique IDs. Type compatibility must be accompanied by semantic compatibility.

### 4.1. Marker interfaces also change behavior

Even an interface with no methods can affect `instanceof`, type-based dispatch, reflection, object classification, and serialization. Therefore, "only adding a marker" does not mean there is no impact on client code.

## 5. Inter-type declaration and `declare parents`

An **AspectJ-style syntax illustration**, not compilable with plain `javac`:

~~~aspectj
public aspect AuditingRole {
    declare parents: demo.Invoice implements demo.Auditable;

    public String demo.Invoice.auditId() {
        return "invoice-audit";
    }
}
~~~

Idea of the snippet:

1. An aspect identifies target type `Invoice`.
2. Declares that `Invoice` will implement `Auditable`.
3. Introduces member `auditId` to satisfy the contract.
4. Weaver checks constraints and creates the corresponding type representation.
5. Consumers use the woven type per the environment's compilation and classloading rules.

This is **concept-oriented syntax**; verify package declarations, syntax, and constraints of the specific AOP compiler when applying. Standard Java compilers do not understand aspect declarations.

### 5.1. Field introduction

An aspect may want to add state:

~~~text
Invoice:
  introduced auditVersion
  introduced getAuditVersion()
  introduced updateAuditVersion()
~~~

But where does the field live? It can be a per-object binary field, a field in an adapter, or an external map keyed by identity, depending on the implementation. Each option has different serialization, concurrency, lifecycle, and equality characteristics.

### 5.2. Scope of the introduction pattern

If a type pattern matches an entire package, every matching class may receive the interface. This creates cascading effects:

- Registries treat more objects as `Auditable` than before.
- Other aspects select join points based on that interface.
- Recompiling source runs into overload ambiguities.
- Serializers may choose different logic for the new types.
- Unit tests on `Invoice` alone miss impacts on other classes.

Choose narrow type patterns and test **negative targets** that must not receive the introduction.

## 6. Static type, runtime type, `instanceof`, and casts

In Java:

- **Static type** determines which methods the compiler allows calling and which overload signatures can be selected.
- **Runtime type** determines whether the actual object belongs to an interface/class.
- **`instanceof`** checks whether the actual object is compatible with the runtime type test.
- **Cast** grants access to the verified contract, yet can throw `ClassCastException` if wrong.
- **`Class.isAssignableFrom`** and reflection report relationships in class metadata.

A caller has:

~~~java
Worker worker = obtainWorker();
worker.work();
if (worker instanceof Tagged tagged) {
    System.out.println(tagged.tag());
}
~~~

This is a non-standalone snippet since it needs `Worker`, `Tagged`, and `obtainWorker`. It shows `worker` has static type `Worker`; `Tagged`-specific methods can only be called when the compiler knows the `Tagged` contract and the runtime object qualifies.

### 6.1. Adapter differs from original target

If `obtainWorker()` returns `TaggedAdapter`, then `instanceof Tagged` is true. If it returns raw `CoreWorker` not implementing `Tagged`, then it is false. An API must state clearly whether every `Worker` it supplies has that capability.

### 6.2. Binary woven while source compiler hasn't seen it

Even when the runtime class actually implements the interface, a **variable declared as `Worker`** does not automatically gain `Tagged` methods on the `Worker` interface. You must use an appropriate static type/cast/type narrowing. To call directly via the concrete type, compilation must use type information consistent with weaving.

## 7. Runnable Java 17 example: adding an interface via adapter without modifying target class

The example runs with **pure JDK 17**, intentionally **without an AOP weaver**. It clarifies the difference between an object with an added capability and an unchanged original class, as well as the impact on overloading, generics, and reflection.

Create **TypeRelationshipDemo.java**:

~~~java
import java.util.List;

public class TypeRelationshipDemo {
    interface Worker {
        String work();
    }

    interface Tagged {
        String tag();
    }

    static final class CoreWorker implements Worker {
        @Override
        public String work() {
            return "core-work";
        }
    }

    static final class TaggedAdapter implements Worker, Tagged {
        private final Worker delegate;
        private final String label;

        TaggedAdapter(Worker delegate, String label) {
            this.delegate = delegate;
            this.label = label;
        }

        @Override
        public String work() {
            return delegate.work();
        }

        @Override
        public String tag() {
            return label;
        }
    }

    static String route(Worker worker) {
        return "Worker";
    }

    static String route(Tagged tagged) {
        return "Tagged";
    }

    static String route(Object value) {
        return "Object";
    }

    static void printTypes(Worker worker, String name) {
        System.out.println(name + " instanceof Worker=" + (worker instanceof Worker));
        System.out.println(name + " instanceof Tagged=" + (worker instanceof Tagged));
    }

    public static void main(String[] args) {
        Worker core = new CoreWorker();
        Worker adapted = new TaggedAdapter(core, "audit");

        printTypes(core, "core");
        printTypes(adapted, "adapted");
        System.out.println("adapted==core=" + (adapted == core));
        System.out.println("core.work=" + core.work());
        System.out.println("adapted.work=" + adapted.work());

        if (adapted instanceof Tagged taggable) {
            System.out.println("adapted.tag=" + taggable.tag());
            System.out.println("route((Tagged)adapted)=" + route(taggable));
        }

        System.out.println("route(adapted)=" + route(adapted));
        System.out.println("route((Object)adapted)=" + route((Object) adapted));

        List<Worker> workers = List.of(adapted);
        System.out.println("workers.element.tag=" + ((Tagged) workers.get(0)).tag());
        System.out.println("Tagged.assignable.from.CoreWorker="
                + Tagged.class.isAssignableFrom(CoreWorker.class));
        System.out.println("Tagged.assignable.from.TaggedAdapter="
                + Tagged.class.isAssignableFrom(TaggedAdapter.class));

        try {
            Tagged invalid = (Tagged) core;
            System.out.println(invalid.tag());
        } catch (ClassCastException error) {
            System.out.println("core.cast=ClassCastException");
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 TypeRelationshipDemo.java
java TypeRelationshipDemo
~~~

**Actual verified stdout:**

~~~text
core instanceof Worker=true
core instanceof Tagged=false
adapted instanceof Worker=true
adapted instanceof Tagged=true
adapted==core=false
core.work=core-work
adapted.work=core-work
adapted.tag=audit
route((Tagged)adapted)=Tagged
route(adapted)=Worker
route((Object)adapted)=Object
workers.element.tag=audit
Tagged.assignable.from.CoreWorker=false
Tagged.assignable.from.TaggedAdapter=true
core.cast=ClassCastException
~~~

### 7.1. Same `work` results yet different objects

`TaggedAdapter.work` forwards to `CoreWorker.work`, so both return `core-work`. Yet `adapted==core` is false: wrapper `P` and target `T` have different reference identities.

### 7.2. Only the adapter has `Tagged`

`TaggedAdapter` implements `Worker` and `Tagged`; `CoreWorker` implements `Worker`. Hence casting `adapted` to `Tagged` succeeds, while casting raw `core` throws. **This is not bytecode-level structural weaving of `CoreWorker`.**

### 7.3. Overload resolution depends on static expression type

The `adapted` variable has static type `Worker`, so `route(adapted)` selects `route(Worker)` even though the runtime object also implements `Tagged`.

The `taggable` variable has static type `Tagged`, so `route(taggable)` selects `route(Tagged)`. Casting to `Object` selects `route(Object)`.

**Overload resolution is compile-time**, unlike virtual method dispatch which chooses an overridden implementation on the runtime receiver.

### 7.4. `List<Worker>` is not `List<Tagged>`

Even though the runtime element is `TaggedAdapter`, `workers.get(0)` has static type `Worker`. Code must cast or type-test before calling the `Tagged` API. Adding an interface does not erase Java's generics rules.

### 7.5. Reflection checks class-level capability

`Tagged.class.isAssignableFrom(CoreWorker.class)` is false, whereas for `TaggedAdapter.class` it is true. A real binary that structurally wove `CoreWorker` to implement `Tagged` could yield a different result; test the exact deployed artifact.

## 8. Changing overload resolution in source code

Suppose a program has two overloads:

~~~java
void inspect(Worker worker) { /* ... */ }
void inspect(Tagged tagged) { /* ... */ }
~~~

These are illustrative snippets, not a standalone program. For an expression of static type `Worker`, the compiler picks the `Worker` overload; static type `Tagged` picks `Tagged`.

If a concrete class is introduced to implement both `Worker` and `Tagged` simultaneously, upon recompiling:

~~~java
inspect(concreteValue);
~~~

can become **ambiguous** if both overloads accept unrelated interfaces and neither is more specific. You must cast explicitly or design a non-ambiguous API.

### 8.1. Runtime object differs from compile-time choice

A runtime change to the type hierarchy **does not automatically rewrite the method descriptor** of a previously compiled call. Old bytecode still targets the already-selected overload, while recompiling source with the new type relation may choose differently or report ambiguity.

This illustrates why **source compatibility and binary compatibility must be examined separately**.

### 8.2. Overriding differs from overloading

Overriding is implementing a method per inheritance/dispatch rules; overloading is multiple signatures sharing the same name. Interface introduction can affect both the method set and subtype relations, yet via two distinct mechanisms.

Do not use the phrase "match method" to conflate compile-time overload selection with runtime implementation dispatch.

## 9. Default methods, collisions, and hierarchy restrictions

Interfaces can have default methods:

~~~java
interface A {
    default String label() { return "A"; }
}

interface B {
    default String label() { return "B"; }
}
~~~

A class implementing both `A` and `B` without an implementation resolving the conflict can hit an error. Structural introduction must not bypass Java method resolution rules.

### 9.1. Class methods and interface defaults

A concrete/inherited class method can take precedence over an interface default in valid situations. However, if the target method has an incompatible return type, access, or `final`/`static` modifier with respect to the contract, the introduction may be invalid.

### 9.2. Java lacks multiple concrete superclass inheritance

A `declare parents` requiring a class to extend two concrete parents does not fit the Java type system. Even replacing one superclass carries constructor/inherited-member constraints.

### 9.3. Final, record, and sealed types

A final class cannot be subclassed. Record classes are final. Sealed types restrict permitted subclasses/implementers.

This affects the design of generated subclass proxies. With **direct binary weaving**, a tool may have different capabilities, yet must still satisfy type rules, class verifier, and applicable constraints. Do not claim a final class forbids every form of interface introduction; nor claim a weaver can always bypass a sealed hierarchy.

## 10. Generics, erasure, and contracts

A generic interface:

~~~java
interface Container<T> {
    T get();
}
~~~

If an `Invoice` type genuinely implements `Container<Invoice>`, the compiler can use that generic contract. However, Java generics use **type erasure** at runtime; `instanceof` does not arbitrarily verify all generic type arguments.

### 10.1. Invariance

Even when `Invoice` is a subtype of `Auditable`, `List<Invoice>` is not automatically a subtype of `List<Auditable>`. If an API is read-only, a wildcard may fit:

~~~java
List<? extends Auditable> view = invoices;
~~~

This line is valid only if `invoices` has a suitable compile-time type and `Invoice` is an `Auditable` in the type system the compiler uses.

### 10.2. Bridge methods and name clashes

A generic interface method may require a bridge method or cause a name clash after erasure. If a method already exists on the target with a signature incompatible with the introduced generic contract, the compiler/weaver must handle it validly or reject it.

Do not infer an introduction is valid solely from the source syntax of the generic parameters.

### 10.3. Raw interface does not prove right type argument

A runtime object might cast to raw `Container`, yet if the implementation returns data violating the `Container<Invoice>` contract, a `ClassCastException` can happen at the use site. The generic contract is something to test, not a decorative annotation.

## 11. Reflection, annotations, and metadata

Structural type changes can affect:

- `Class.getInterfaces()`/`getGenericInterfaces()`.
- `Class.isAssignableFrom()`.
- `Class.getMethods()`/`getDeclaredMethods()`.
- `Method.getDeclaringClass()`.
- Method/Type annotations and generic metadata.
- `Object.getClass()`.
- Framework-neutral scanners/registries based on marker interfaces.

If the class definition itself was woven, reflection on that class can see type/method additions. If the introduction belongs only to a proxy, reflection on the proxy can see interfaces that reflection on the target does not.

### 11.1. `getMethods` differs from `getDeclaredMethods`

`getMethods` examines public methods accessible from the type, including inherited methods per the Java reflection contract; `getDeclaredMethods` focuses on methods declared directly in the class. They are not identical.

An introduced method may be represented on different classes depending on the mechanism. Verify the actual type being observed.

### 11.2. Annotations on an implementation do not automatically appear on interface/proxy

Annotation placement and inheritance rules differ across annotation targets, methods, classes, and interfaces. Do not assume an implementation method's annotations appear when reflecting only on the interface `Method`.

### 11.3. Indirect impacts

A serializer, validator, object mapper, or policy registry may branch based on interfaces. Adding an interface to a class can cause those components to change behavior even though their own source did not change.

## 12. Class loaders, weaving phase, and loaded classes

Java class identity is not just the binary name; the **defining ClassLoader** is part of runtime type identity.

Two interfaces with the same name loaded by two different defining loaders can be incompatible. This leads to:

- `ClassCastException`.
- `LinkageError` or visibility issues.
- `isAssignableFrom` returning false even though class names look identical.
- Plugin/service modules not seeing the introduced API.
- Runtime deployed types differing from build/test.

### 12.1. Weaving at the right time

If type relationships must change in the binary, weaving usually must happen in a phase where the runtime type can still be defined with the new structure. Do not assume that once the JVM has loaded a class, superclass/interfaces can be arbitrarily changed via redefinition.

### 12.2. Weaving scope

If the build only weaves package A while production loads a same-named class from another module/loader, behavior can differ. Ensure target-type mappings, weaving configuration, and generated artifacts are consistent.

### 12.3. Consumers compiling against type introduction

Consumer source using `Invoice` as an `Auditable` may need to compile in an environment that understands the type introduction. If run with raw unwoven `Invoice`, casts, method references, or links may fail depending on the situation.

Conclusion: **compile-time type view and runtime bytecode must align**.

## 13. Source, binary, and behavioral compatibility

Three perspectives:

| Kind | Question |
|---|---|
| **Source compatibility** | Can old source recompile against the new type? |
| **Binary compatibility** | Can already-compiled bytecode link and run? |
| **Behavioral compatibility** | Are results, dispatch, side effects, and type-based policies still right? |

For example, a class adding an interface may keep old methods so old binary consumers using those methods still run, yet source recompilation may hit **overload ambiguity**. A library using `instanceof` to branch may change behavior even with no compilation error.

### 13.1. API contract is a public dependency

If the `Auditable` interface is a public API introduced into many classes, a new version of `Auditable` adding an abstract method may require updating those implementations. Structural introduction cannot remain a hidden, unversioned build detail.

### 13.2. Compile/test/production parity

Tests must run against the **post-weave artifact** and deployed runtime, not only initial source classes. If some runtime nodes use the type introduction while others do not, cast/discovery behavior can be inconsistent.

### 13.3. Compatibility depends on consumers

A consumer only using `Worker.work` may be unaffected by a `Tagged` introduction. A consumer using `Tagged` casts or interface-based serializers can be heavily affected. There is no absolute compatibility statement without knowing use sites.

## 14. Serialization and persistence

An introduced field or interface can alter serialized form or the serializer branch chosen.

Questions:

- Does the introduced field belong in serialized state?
- Do `SerialVersionUID` or binary compatibility change?
- Does the adapter/proxy handler/delegate have a serializable contract?
- Does deserialization on an unwoven runtime lack capabilities?
- Does a new marker interface alter serialization strategy?
- How is old-version data read by the new class?
- Do external persistence mappers using reflection see the new members?

**A `Serializable` marker does not guarantee that the object graph and handler/delegate state serialize properly.** If introduced fields hold mutable/global state, the lifecycle is even trickier.

## 15. Reference identity, equality, and caches

An adapter `P` wrapping target `T` usually has **`P != T`** by reference identity. Even though both represent one logical service, the two objects have different monitors, lifecycles, and hash/identity semantics.

If a cache uses `P` as key, raw `T` may miss the entry. An `IdentityHashMap` definitely distinguishes two references when they are two objects.

Do not forward `equals` one-way from adapter down to target:

~~~text
P.equals(T) = T.equals(T) = true
T.equals(P) = false
~~~

This can violate symmetry when `T` keeps default identity equality.

To cache by business entity, use an **immutable business ID** with a clear contract instead of forcing proxy and target to share object identity.

## 16. Introduced mutable state and concurrency

Suppose an introduction adds a mutable counter to each `Invoice`:

~~~text
Invoice:
   introduced int auditCount
   introduced incrementAuditCount()
~~~

If the same `Invoice` instance is operated on by multiple threads, incrementing with `++` can still suffer **lost updates**. Structural introduction does not add synchronization automatically.

If state is stored in a shared aspect field or external map instead of a per-object field, multiple `Invoice`s can share state and require different concurrency controls.

Consider:

- Immutable introduced metadata.
- `AtomicInteger`/`AtomicLong` if an atomic counter is needed.
- Locks protecting multi-field invariants.
- `ConcurrentMap` with the right key/lifecycle policy.
- `ThreadLocal` for per-thread state, with cleanup.
- Per-instance data isolation when semantics are genuinely per-object.

### 16.1. Initialization and lifecycle

Introduced fields need reliable initialization before new methods are called. Constructors, serialization, cloning, and reflective instantiation can go through different paths. Test that state is ready on every object creation path.

### 16.2. External state map retention

If an aspect holds `Map<Target, State>` with strong references, the map can keep targets alive long. Weak-key/caching strategies also need testing for equality, GC, and concurrency. Do not use `identityHashCode` as an absolute unique ID.

## 17. Structural introduction can alter pointcut matches

Aspect A adds `Auditable` to `Invoice`; aspect B has a type-based pointcut selecting methods on `Auditable` objects.

If B applies based on the woven hierarchy, A's introduction can cause **B's join point set to change**. This is a semantic dependency even though the two aspects do not call each other.

Yet exact matching also depends on:

- Call vs execution join points.
- Static declaring type vs runtime target type.
- Type-pattern semantics of the AOP language.
- Weaver precedence and instrumentation phase.
- Proxy interface introduction vs binary structural changes.
- Class loader and package scope.

Do not assume every pointcut will match by the same rules when type hierarchy changes. Positive and negative matching tests are required.

### 17.1. Multiple introductions

Two aspects may try to add the same method with different implementations, or introduce interfaces with default conflicts. An explicit conflict/precedence policy is needed; never trust one aspect to automatically "beat" another.

### 17.2. Other advice can still be bypassed

If the capability only exists on proxy `P`, direct calls on `T` do not automatically pass through `P`. If introduced behavior depends on advice at `P`, control reference distribution and self-invocation per the actual mechanism.

## 18. When should structural introduction be used?

It can be reasonable if:

1. Multiple target types genuinely need a shared public capability/interface.
2. That contract has a clear meaning and a sufficiently correct implementation.
3. The build/weaving pipeline is tightly managed.
4. Patterns limit the target set and are tested on both included and excluded types.
5. Consumers genuinely need the type-level contract.
6. Source/binary/behavioral compatibility are evaluated.
7. Class loaders and deployment share the same woven type information.
8. Aspect-based organization improves clarity over the hidden cost of API changes.

Structural type changes are unnecessary if the goal is merely:

- Logging invocations.
- Measuring method duration.
- Counting operations.
- Checking permissions at a method boundary.
- Caching results without exposing a new interface.

Those goals can usually use advice, decorators, or clear composition.

## 19. Simpler option: explicit interface

If the source class is under your control and the capability is truly a domain contract:

~~~java
final class Invoice implements Auditable {
    @Override
    public String auditId() {
        return "...";
    }
}
~~~

This is an illustrative snippet, not standalone. Benefits:

- Type relationship is visible directly in source.
- Easy for IDEs, the Java compiler, and reviewers to recognize.
- No hidden weaving requirement for type-checking.
- Tests do not have to guess whether the object received the introduction.

Drawback: must edit multiple classes, which can create repetition or mix concerns into the domain if the introduction serves a purely crosscutting role.

## 20. Another option: adapter, decorator, and composition

An adapter can expose a new interface only at the boundary where needed:

~~~text
Raw Invoice T
      |
      v
AuditableInvoiceAdapter P
      |
      v
Consumer sees Auditable
~~~

Advantages:

- No need to modify original class binaries.
- Applicable to third-party types.
- Clear capability boundary when the API returns the adapter.
- Easy to unit test independently.

Disadvantages:

- Two object identities.
- Callers holding raw `T` do not automatically see `Auditable`.
- Cast/reflection behavior on `T` differs from `P`.
- Equality/`hashCode`/serialization need separate contracts.
- Delegates can miss methods or misalign concurrency boundaries.

If the goal is merely attaching metadata to a class without callers casting, a metadata registry may also suffice, provided class loaders/lifecycles are controlled.

## 21. Evaluation order and migration workflow

A migration plan should include:

1. **List use sites:** casts, `instanceof`, reflection, overloads, registry lookups.
2. **Draw before/after type graphs:** interfaces, superclasses, inherited/default methods.
3. **Identify the mechanism:** woven binary vs proxy/adapter.
4. **Verify method contracts:** returns/exceptions/thread safety/semantics.
5. **Check collisions:** signatures, generics erasure, default methods.
6. **Check `final`/sealed constraints** and class loading.
7. **Create compiler tests:** before/after source and overload ambiguities.
8. **Create runtime tests:** cast, `instanceof`, and `isAssignableFrom` on real objects.
9. **Create reflection/serializer tests:** on deployed binaries, not just type mocks.
10. **Check object vending points:** does the factory return `P` or `T`?
11. **Check identity:** equality, cache keys, lock monitors.
12. **Check concurrency:** introduced fields/state are thread-safe if needed.
13. **Check pointcut interactions:** do other advice match more broadly?
14. **Check old/new artifacts:** linkage and deploy consistency.
15. **Document API/versioning:** limits of type capability and fallback when unwoven.

## 22. Testing matrix

| Scenario | What to verify |
|---|---|
| Raw target does not implement capability | `instanceof` false, cast fails when misused |
| Adapter implements capability | `instanceof`/cast succeeds on adapter |
| Structurally woven target | Runtime `Class` has new interface/member |
| Proxy and target in same workflow | Reference identity differs, even though delegate result matches |
| Static type `Worker` | Only `Worker` methods callable directly |
| `Worker`/`Tagged` overloads | Compiler chooses by static type |
| Concrete class implements both interfaces | Ambiguous overloads handled |
| Generic `List<Worker>` | Not automatically treated as `List<Tagged>` |
| Reflection class relation | `getInterfaces`/`isAssignableFrom` matches deployed type |
| Introduced method | Return/exception semantics match contract |
| Default method conflicts | Compiler/weaver reports or valid override exists |
| Final/sealed types | No invalid hierarchy created |
| Class loader isolation | Type identity and casts not confused |
| Serialization | Old/new data handled properly |
| Factory/distribution | Callers receive right object with capability |
| `HashMap`/`IdentityHashMap` | Equality/caching do not confuse `P` with `T` |
| Concurrent mutable field | No lost updates |
| Woven-type consumer vs raw runtime | Mismatch detected |
| Other aspects by interface pattern | Pointcut matches controlled |
| Negative target types | No accidental interface introduction |
| API version bump | Source/binary/behavioral contracts preserved as required |

## 23. Common mistakes

**1.** Assuming before/around advice alters Java inheritance by itself.

**2.** Assuming that if a proxy implements `Tagged`, the raw target also implements `Tagged`.

**3.** Equating overload resolution with runtime method dispatch.

**4.** Ignoring compiler static type when calling introduced methods.

**5.** Casting a raw target lacking the introduced interface and being surprised by `ClassCastException`.

**6.** Assuming a marker interface has no behavioral impact.

**7.** Adding an interface without supplying a contract-compliant method implementation.

**8.** Failing to check default method conflicts.

**9.** Thinking invariant generics turn covariant after introduction.

**10.** Assuming a `final` class can be subclassed like an ordinary class.

**11.** Thinking an already-loaded class can arbitrarily swap superclasses/interfaces in the JVM.

**12.** Enabling weaving during tests while leaving it off in deployment.

**13.** Failing to notice recompilation causes overload ambiguity even though old binaries still run.

**14.** Using an adapter `equals` that is asymmetric with the target.

**15.** Forgetting `ClassLoader` type identity boundaries.

**16.** Assuming source annotations on the target always appear on proxy methods.

**17.** Using unsynchronized introduced mutable fields on shared objects.

**18.** Failing to test other aspects' pointcuts after hierarchy changes.

**19.** Using an overly broad interface and having many methods throw `UnsupportedOperationException`.

**20.** Choosing structural weaving when a small explicit interface/adapter already satisfies the requirement.

## 24. Review questions and answers

**Question 1.** Before an `Invoice` method, there is logging advice. Does `Invoice` implement `Auditable` yet?

**Answer:** Not yet; behavioral advice does not automatically perform type introduction.

**Question 2.** `TaggedAdapter` implements `Tagged` and delegates to `CoreWorker`. Can raw `CoreWorker` be cast to `Tagged`?

**Answer:** No, unless the `CoreWorker` class actually has that type relationship via another mechanism.

**Question 3.** Why does `route(adapted)` select `Worker` in the demo?

**Answer:** The static type of the `adapted` variable is `Worker`, and overloads are resolved at compile time.

**Question 4.** Why does `route(taggable)` select `Tagged`?

**Answer:** The `taggable` variable has static type `Tagged`.

**Question 5.** Can a truly woven `CoreWorker` implementing `Tagged` alter reflection?

**Answer:** Yes, if the deployed runtime `Class` contains the new interface.

**Question 6.** Does `List<Invoice>` automatically become `List<Auditable>` when `Invoice` extends/implements `Auditable`?

**Answer:** No, generics are invariant.

**Question 7.** Why can a marker interface still change a serializer's behavior?

**Answer:** A serializer may pick a strategy based on `instanceof` or interface metadata.

**Question 8.** When two unrelated interfaces share a default method, what error can an introduction encounter?

**Answer:** Method conflict, requiring a valid resolving implementation.

**Question 9.** Can a `final` class have a subclass proxy?

**Answer:** No, under Java subclassing rules.

**Question 10.** Is structural weaving always the same as a subclass proxy?

**Answer:** No; direct binary weaving and subclassing are two different mechanisms.

**Question 11.** Can source recompilation fail even though old bytecode still links?

**Answer:** Yes, for instance if an overload becomes ambiguous.

**Question 12.** Why can `Class.isAssignableFrom` return false even when two interface names look identical?

**Answer:** They may have been defined by different `ClassLoader`s.

**Question 13.** Is an introduced mutable field `count++` thread-safe by default?

**Answer:** No, concurrency still requires synchronization/atomic state.

**Question 14.** Is another aspect selecting `Auditable` join points affected by the introduction?

**Answer:** Possibly, because the new type hierarchy alters the matching set.

**Question 15.** Should structural introduction be used just to log an operation?

**Answer:** Usually unnecessary; a method-level advice or decorator suffices.

**Question 16.** When runtime hands out raw `T` while documentation promises capabilities on `P`, where does the bug lie?

**Answer:** An inconsistent factory/distribution contract regarding which object is supplied to callers.

## 25. Summary diagram

~~~text
             NEED TO ADD CAPABILITY?
                       |
                       v
            Need real Java subtype?
              /              \
            NO               YES
              |                |
              v                v
          Advice or     Can edit source?
          metadata          /       \
                          YES        NO
                           |            |
                           v            v
                    implements       Structural
                    directly         introduction?
                           |            |
                           +------+-----+
                                  |
                                  v
                  Identify runtime mechanism
                 woven class / adapter / proxy
                                  |
                  +---------------+----------------+
                  |               |                |
                  v               v                v
              instanceof        overload         reflection
              cast/identity     static types     class metadata
                  |               |                |
                  +---------------+----------------+
                                  |
                                  v
                       Contract + QA migration
                   compile/runtime consistency,
                   generics, compatibility, state,
                   class loaders, pointcut effects
~~~

**Conclusion:** Type relationship introduction is a form of **structural crosscutting** with direct consequences for client code. You must distinguish **the type of a woven class** from **an extended type belonging only to a proxy/adapter**; verify `instanceof`/casts, static overload selection, generics, reflection, and object identity on the exact object. Every introduction must also uphold Java type rules, interface contracts, source/binary/behavioral compatibility, versioning, concurrency, and effects on other pointcuts. Only use type changes when there is a genuine capability-level contract; if only behavior needs adding, advice or an explicit adapter is usually easier to reason about.

## References

- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): structural crosscutting and inter-type declarations in an AOP language.
- [JLS 17 — Types](https://docs.oracle.com/javase/specs/jls/se17/html/jls-4.html): Java type system.
- [JLS 17 — Classes](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html): class hierarchy and method rules.
- [JLS 17 — Interfaces](https://docs.oracle.com/javase/specs/jls/se17/html/jls-9.html): interfaces/default methods.
- [JLS 17 — Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html): casts, `instanceof`, overload resolution.
- [JLS 17 — Binary Compatibility](https://docs.oracle.com/javase/specs/jls/se17/html/jls-13.html): binary compatibility.
- [Java SE 17 — Class](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html): reflection, assignability.
- [Java SE 17 — Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): interface-based proxy capabilities.