# When to Fix Type Design Directly Instead of Extending via Aspects

## 1. The architectural question behind a type extension

In **Aspect-Oriented Programming (AOP)**, advice can intervene at existing join points. Some advanced AOP models also support **structural crosscutting**: bringing in methods, fields, interfaces, or additional capabilities via introductions, mixins, proxies, code generation, or source/bytecode weaving, depending on the tool.

That capability is useful when a cross-cutting concern must appear across many types. However, "the tool can add it" **does not automatically mean it is a good design choice**. When a business type itself lacks an essential method or invariant, using an aspect to "patch" the API can hide an incomplete type design, cause hard-to-spot compile/runtime bugs, and increase toolchain coupling.

For example: `Invoice` must always have `invoiceId`, `status`, and valid state-transition rules. If the published API does not expose that data, using an aspect to introduce `getStatus()` or an external map `Invoice -> status` can create two sources of truth. When status is a **core business invariant**, it is usually better to fix the **model/type** explicitly.

Conversely, if you need to attach `traceId` across many different operations to trace requests without changing each domain type's contract, an observational aspect or scoped context may be more reasonable.

### Decision principle

> **If a capability is intrinsic to the object, belongs to the contract every valid client must know, or protects a domain invariant, prefer editing the type/API/implementation directly. If the capability is primarily a cross-cutting concern, does not alter the type's semantic contract, and has clear scope and lifecycle, AOP can be an appropriate solution.**

This is an **architectural heuristic**, not an absolute law. For third-party code, an uneditable legacy binary, or hundreds of types sharing a capability well supported by a weaving tool, introduction can be the right trade-off. Evaluate based on **contract**, **cost**, **source control**, **toolchain**, **testability**, and **data lifecycle**.

### After this lesson, you will

1. Distinguish **direct class/interface edits**, **composition/decorators**, **AOP advice**, and **structural introductions**.
2. Identify **domain invariants, identity, lifecycle**, and operations intrinsic to a type.
3. Know when to add fields/methods/interfaces directly rather than stashing state in proxies/aspects.
4. Understand differences between types seen in **source/compiler**, **runtime proxies**, and **woven classes**.
5. Evaluate trade-offs in LSP, API discoverability, binary compatibility, source compatibility, serialization, and migration.
6. Analyze Java constraints: `final`, `record`, sealed hierarchies, constructors, visibility, and generic erasure.
7. Design extensions when source cannot be edited: interface adapters, wrappers, external associations, or tool-specific introductions.
8. Avoid using aspects to **hide design flaws**, **bypass permissions**, **multiply side effects**, or store state in the wrong scope.
9. Run a Java 17 example contrasting **a class directly implementing a capability** with **a proxy adding an interface**, and explain stdout.
10. Apply a decision matrix, exercises, and review checklist to a real system.

**Scope:** **general** basic and advanced Aspect/AOP knowledge. Do not equate the syntax, features, or precedence of one engine with all AOP tools.

## 2. Four ways to solve "add a capability to an object"

Suppose the system has `Document` with `read()` and `save()`. New requirement: every document has `revisionId()`, and every `save()` call needs latency measurement.

There are four main design directions:

| Approach | What changes | Strengths | Risks/limitations |
| --- | --- | --- | --- |
| **Edit class/interface directly** | The object type's API and implementation. | Clear type contract for compiler/IDE; easy to protect invariants. | Requires owning source; versioning/migration. |
| **Composition/decorator** | Create wrapper implementing corresponding abstraction. | Explicit, easy to test, no weaving engine needed. | Callers must use wrapper; different identity/original type. |
| **Advice at join point** | Behavior around existing operations. | Fits logging, tracing, metrics, crosscutting policies. | Does not by default add members to type; call paths can bypass. |
| **Structural introduction/mixin** | Adds interface/method/state at engine-supported level. | Can apply capability uniformly across many types. | Syntax/toolchain/type view, conflicts, and complex lifecycles. |

You do not have to choose **only one**. An effective design is often:
- `revisionId` is **core data** -> edit the domain type or a typed interface.
- `save()` latency metric is **cross-cutting observation** -> use advice or appropriate instrumentation.
- A compatibility adapter for an uneditable partner -> wrapper or introduction when needed.

### 2.1. "Extending with an aspect" has multiple meanings

A mechanism with only before/after/around advice **does not mean structural introductions exist**. A JDK dynamic proxy can create an object implementing an additional interface, yet **does not edit the target class**. A generated subclass with new members only alters the subtype, not the base declaration. A weaver can modify class artifacts where supported, yet still remains subject to Java/JVM/build constraints.

Before deciding, answer: **what is the tool adding, to which object/class, at compile time or runtime?**

### 2.2. "Fixing type design directly" is not just adding a getter

It may require:
- Defining a more accurate business interface.
- Splitting a class with too many responsibilities.
- Moving state/invariants to the right aggregate owner.
- Using value objects instead of loose strings/numbers.
- Creating constructors/factories guaranteeing valid state.
- Refining generic bounds, error models, or lifecycle APIs.
- Refactoring inheritance into composition.
- Publishing clear sealed subtypes/variant states.

If the problem is a domain model missing boundaries, adding a method via weaving still has not fixed the **conceptual model**.

## 3. Strong signals for editing the type directly

### 3.1. The property is part of business identity

A `Customer` needs `customerId`, a `Payment` needs `paymentId`, an `Order` needs `orderId`. If the system is only valid when every instance carries that identifier, it should usually be a **field or value object in the domain contract**, not data tacked on temporarily when an advice runs.

Why?
- Constructors/factories can validate the ID immediately.
- Compiler and tests see the ID requirement.
- Serialization/database mapping can be designed consistently.
- Every call path (including direct target calls) sees the same source of truth.
- No reliance on proxy instances and separate registries to look up IDs.

A correlation ID for telemetry is different: it describes an **execution turn**, not necessarily the persistent identity of each domain entity.

### 3.2. The new method expresses a core business operation

If `Account.transferTo(...)` has balance rules, idempotency, and atomicity, "introducing" the method via an aspect can obscure critical logic and move responsibility out of the aggregate/service authorized to enforce invariants.

If the method is a primary operation every caller must understand, put it into the proper **public API** with clear implementation/tests. Advice can complement it with tracing, metrics, or policy around that operation without replacing the domain method.

### 3.3. Invariants must hold across every access path

For example, an `InventoryItem` must always satisfy `reserved <= available`. If only an interceptor on a proxy guards this condition, a direct target call or self-invocation bypassing the proxy can break the invariant.

When an invariant is **mandatory** for all state changes, place validation/updates inside the right owner/trusted boundary. An aspect can observe or enforce additional policy, yet should not be the sole guardian of an object's internal truth if interception coverage is unproven.

### 3.4. The compiler must guarantee usability

A new API requires every consumer to see `Auditable.auditId()` and be compiler-checked. If the type's source is editable, implementing the interface explicitly usually carries less risk than relying on a weaving/generation step where IDE/tests and production might use different artifacts.

If only a runtime proxy implements `Auditable`, the original variable `Document d` does not automatically have `auditId()`; callers must cast or be handed a typed adapter. **Compile-time visibility** is a real architectural requirement, not mere IDE convenience.

### 3.5. State has complex lifecycle or dependencies

An introduced field holding a database resource, listener, mutable buffer, or task controller requires initialization and cleanup at exact times. Constructors, factories, `close()`, owners, and invariants can be expressed far more clearly when state belongs to an explicitly defined class/component.

If aspect state lives in a global registry `Map<Target,State>`, the registry can retain targets longer than intended. If state lives in a handler, two wrappers for the same target can hold two states, fragmenting the source of truth.

## 4. Signals permitting aspect priority

An aspect fits when most of these conditions hold:
- The concern applies across **many types or join points** by a clear rule.
- The concern is primarily **cross-cutting observation** or a published policy.
- It does not distort core invariants or require adding mandatory properties to the domain schema.
- The interception mechanism reliably covers the exact paths requiring handling.
- Behavior can be tested independently and integration-tested with targets.
- State is mostly safely immutable/shared or local to each invocation.
- It does not depend on an introduced interface unknown to compilers/consumers.
- Clear policies exist when advice throws, skips, retries, short-circuits, or goes async.
- Build/deployment pipelines for introduction/weaving are controlled if used.
- Duplication reduction outweighs framework/toolchain coupling.

Typical examples:
- Measuring duration across many operations.
- Attaching correlation IDs to logs within an authenticated scope.
- Collecting per-attempt and per-logical metrics.
- Auditing invocations per a published policy.
- Propagating an orthogonal concern across components when domain APIs should not carry instrumentation-only parameters.
- Introducing a **narrow capability** to many legacy objects when source cannot be edited and runtime/toolchain are controlled.

### 4.1. Aspects do not have to be "invisible"

Authorization, retries, or fallbacks can validly **change behavior** if APIs/architecture publish the corresponding policies. Yet if a policy is mandatory, it must be guarded at a trusted boundary with bypass paths tested, rather than assuming every call goes through a proxy.

### 4.2. A reasonable division of responsibilities

~~~text
Domain type:
  business identity
  invariants
  state transitions
  primary APIs

Cross-cutting aspect:
  tracing
  metrics
  optional structured audit
  consistent policy at verified boundaries

Infrastructure adapter:
  protocol conversion
  serialization
  external dependency mapping
~~~

The diagram is a suggested split of responsibilities, not a claim of one universal architecture for every application.

## 5. "Nature of the object" vs "nature of a single use"

Two easily confused situations:

**Scenario A — Each invoice has an issued identifier:** This is data of the **invoice entity**. If the ID changes when creating another proxy, that may be a bug. It should live in the type contract or a persistent owner.

**Scenario B — Each request operating on an invoice has a trace ID:** This is data of the **invocation/logical operation**. One invoice can be read by multiple concurrent requests with different trace IDs. Storing `currentTraceId` in an invoice field or per-target aspect field is the wrong scope.

| Question | Belongs to type/domain | Belongs to invocation/context |
| --- | --- | --- |
| Should two requests on the same object see the same value? | Usually yes, depending on property. | Usually no. |
| Does the value need long-term serialization/persistence? | Possibly yes. | Usually no. |
| Must constructors/factories validate it? | Usually yes. | Root context entry usually validates. |
| Is it business-relevant without AOP? | Yes. | May serve observability only. |
| Must it be readable on direct-target calls? | Usually yes. | Depends on instrumentation coverage. |
| Can multiple threads update it concurrently? | Needs domain synchronization. | Needs per-call/task isolation. |

Sometimes **a persistent audit ID** belongs to the entity, while the **audit turn's trace ID** belongs to the flow. Name clearly to avoid turning a cross-cutting concern into a business field or vice versa.

## 6. Interface introduction does not fix an API missing a contract

Suppose a type only has:

~~~java
interface Reader {
    String read(String key);
}
~~~

One day every caller **must** know the data's owner ID to enforce permissions. If only a proxy adds `Owned.ownerId()`, then:
- The original target still lacks the `Owned` contract.
- Callers holding the target can bypass the proxy.
- Two proxies can return different owner IDs if the handler owns state.
- The compiler does not guarantee every `Reader` has an owner ID.
- A code path using plain `Reader` gets no type guarantee.
- An owner ID from untrusted input in a handler could be spoofed.

If ownership is a **mandatory property of every `Reader` in the domain**, consider defining:
- `OwnedReader extends Reader`, having `ownerId()`.
- A validated `record OwnerId(...)`/value object.
- Factories returning only owner-guaranteed types.
- An explicit authorized operation boundary.
- Domain tests independent of interception.

An aspect can provide tracing/auditing for `OwnedReader`, yet should not be the sole source of a mandatory domain property.

### 6.1. When does interface introduction make sense?

An integration with a third-party library has many objects, and the app only needs to attach an **auxiliary capability** for instrumentation without editing source. If proxies or weavers have a clear contract and all consumers receive properly typed objects, introduction can reduce boilerplate.

For instance, a `TraceTagged` marker used to recognize wrappers at instrumentation boundaries can fit; do not use that marker in place of authorization or business data that must live on the real target.

### 6.2. Do not call proxy interface introduction "the target implements it"

With JDK dynamic proxy, only the proxy object implements the configured interfaces. The original target does not change its class definition and gains no new fields merely from the handler. If a weaver genuinely alters the class artifact, behavior/reflective visibility can differ; verify that engine and build pipeline.

## 7. Case of adding a field: do not create two sources of truth

A dangerous situation:

~~~text
Order.class:
    status = SHIPPED

Aspect Registry:
    Map<Order,Status> shadowStatus
    shadowStatus[order] = PAID
~~~

Who owns status? One caller reading `order.status` sees `SHIPPED`, while an introduced getter returns `PAID`. There is no consistent interpretation without explicitly defining one authoritative system and guaranteed synchronization.

### 7.1. Fields should live where invariants are enforced

If status drives `ship()`, `cancel()`, `refund()`, transition logic should usually reside in the domain owner rather than being split between an original field and an external registry just so an aspect can "add a property."

### 7.2. When external associations can fit

An external association `Target -> MetricsBucket` can be reasonable when:
- Metrics are only auxiliary metadata.
- They do not affect business methods.
- Mappings use proper identity and bounded lifecycles.
- The owner removes entries when targets expire.
- No strong keys/values keep targets alive indefinitely.
- Concurrent updates are handled.

This is **observability state**, not a mandatory new domain field.

### 7.3. Per-proxy state differs from per-target state

Two wrappers around the same target can have two separate fields. If the requirement is "all references to the target share one unified property," state in the handler **does not automatically satisfy it**. Editing the type directly unifies the owner when source is controlled; otherwise, use a canonical adapter or identity registry with cleanup and documented semantics.

## 8. Change methods directly when logic must be read and maintained as domain code

An added method carrying substantial business logic has:
- Input validation.
- Transaction boundaries.
- State transitions.
- Error types.
- Idempotency guarantees.
- External system side effects.
- Compensating actions or undo behavior.
- Persistence/schema contracts.

Implementing it via introduction/weaving can be technically feasible, yet increases difficulty:
- Readers of `Account` source do not see `transfer()`.
- IDE refactoring may not understand ITD.
- Unit tests on unwoven targets differ from integration runtime.
- Builds must follow the corresponding toolchain.
- Method names/signatures can conflict when the domain adds members later.
- Linkage errors appear if client/runtime artifacts drift.

When domain source is under your control and the capability is needed long-term, usually put the method in the appropriate class/service with API docs and tests. Aspects outside measure performance/audit per contract.

### 8.1. Is the method just a pure utility?

If the new method is a pure helper to format an ID, consider:
- Utility function.
- Value object method.
- Interface default method.
- Extension via composition/adapter.

Structural AOP may be too much infrastructure for a simple helper.

### 8.2. A crosscutting method that depends on domain data?

For example, `validatedCopy()` applied across many value objects. If each type's invariants differ, an aspect trying to "introduce" generic validation may lack information. A typed `Validatable` contract with explicit implementations on each type, or an explicitly registered validator service, may be clearer. AOP only fits if the crosscutting logic is genuinely uniform.

## 9. LSP and substitutability: added members must still behave rightly

The **Liskov Substitution Principle (LSP)** reminds us that substituting an implementation/object at an abstraction boundary must not break a compliant client.

If a proxy implements `PaymentPort` and an auxiliary interface:
- `PaymentPort.charge()` must still preserve result, exception, and side-effect semantics.
- Do not automatically retry non-idempotent operations outside the contract.
- Do not turn failures into `false`/0 masquerading as success.
- `equals`, `hashCode`, identity, and `getClass()` can differ from the target; if callers are permitted to depend on them, the proxy is not a complete substitute.
- `synchronized(proxy)` and `synchronized(target)` are two distinct monitors when they are two objects.
- Async result/stream resource lifecycles must keep their promises.

### 9.1. Compatibility under an abstraction differs from "completely identical"

A proxy can validly substitute for the target when callers use only the interface, yet fail when callers cast to the concrete target class. A weaver preserving target identity can still alter errors/returns if advice mutates them. Do not equate **type assignability** with **behavioral substitutability**.

### 9.2. Identify semantic ownership

If a property determines a postcondition, who is responsible for ensuring correctness?
- Target/domain owner.
- Adapter with a clear contract.
- An external service holding authoritative state.
- Verified AOP introduction.

Never let two components both claim authority without a consistency contract.

## 10. Constraints of the Java type system and JVM

### 10.1. Final classes/methods

A `final class` cannot be subclassed in standard Java, and a `final method` cannot be overridden in a subclass. However, a final class can be **wrapped by an interface proxy or decorator** if a suitable abstraction exists. Do not infer that `final` forbids all forms of AOP.

### 10.2. Records

A Java record is a declared data-carrier class and is implicitly final. It fits **immutable value objects** carrying core state with invariants in compact constructors. A proxy subclassing a record is not a valid direction under standard Java rules.

To give a record an additional persistent business property, usually edit **record components/schema** and handle required migrations rather than keeping a shadow field in an aspect. Also evaluate compatibility: changing record components affects constructors, accessors, equality, and serialization.

### 10.3. Sealed hierarchies

A sealed interface/class controls permitted subtypes. You cannot assume a runtime-generated proxy is permitted to implement/join any sealed hierarchy type arbitrarily. If domain variants need extending, editing `permits`/subtype design directly is clear when you own source.

### 10.4. Constructors and initialization

Adding fields requires an initialization point. With direct types, constructors/factories/initializers guarantee invariants. With weaving/introduction, understand when instances are created, lazy vs eager, and whether the target constructor is actually intercepted. An interface proxy built **after the target exists** does not inject the handler's fields into the target's constructor.

### 10.5. Generics/erasure

Two methods `process(List<String>)` and `process(List<Integer>)` in the same Java class share the same erasure and cannot coexist as normal overloads. An introduction can trigger a name clash even when aspect and target sources look different. Let the compiler/type system check early via clean APIs, or test the exact transformation toolchain.

### 10.6. Classloading and binary artifacts

Java runtime type identity consists of class name and defining loader. Unwoven source classes and woven binaries present different API views; clients compiled against woven artifacts while production loads unwoven classes can hit linkage failures.

Do not assume a runtime agent can arbitrarily add methods/fields/interfaces to **already-loaded classes**: structural class redefinition is limited. Check compile/load phases and JVM tool support. If source can be edited directly, build consistency is usually easier to manage.

## 11. A Java 17 example: a mandatory capability belongs in the official API

Imagine a digital wallet with:
- `Wallet.credit(amount)`: increases balance by exact `amount` when valid.
- `Wallet.balance()`: reads balance.
- `Auditable.auditId()`: returns a persistent audit identifier.

If the audit ID is genuinely **part of the wallet contract**, we want the compiler to know implementations must provide it. We can define `AuditedWallet extends Wallet, Auditable` and require factories/APIs to return that type.

Alternatively, wrap a `Wallet` with a proxy additionally implementing `Auditable`. That proxy has an audit ID, yet the original target lacks that capability. This makes sense for wrapper metadata; it is not equivalent to adding persistent identity to every wallet object.

### 11.1. Direct design: the type expresses the promise

~~~text
AuditedWallet extends Wallet, Auditable
          |
          +-- DirectWallet implements AuditedWallet

Caller receives AuditedWallet
   -> compiler knows balance(), credit(), auditId()
   -> constructor guarantees valid auditId
   -> all methods in DirectWallet see the same state
~~~

### 11.2. Proxy design: capability exists only on the wrapper

~~~text
PlainWallet implements Wallet
           ^
           | delegates
Proxy implements Wallet, Auditable
           + auditId from handler
           + credit/balance forwarded to PlainWallet

Caller holding original PlainWallet: no Auditable.
Caller holding proxy: has Auditable.
~~~

Both models can be useful, yet you must describe accurately who owns the contract.

## 12. Runnable Java 17: direct type modification vs adding interface via proxy

The program below simulates both approaches. It uses no weaver and **does not modify the target class with AOP**; JDK dynamic proxy introduces the auxiliary interface **only on the proxy object**.

Create file **`DirectTypeVsAspectDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class DirectTypeVsAspectDemo {
    interface Wallet {
        int credit(int amount);
        int balance();
    }

    interface Auditable {
        String auditId();
    }

    interface AuditedWallet extends Wallet, Auditable { }

    static final class DirectWallet implements AuditedWallet {
        private final String auditId;
        private int balance = 10;

        DirectWallet(String auditId) {
            if (auditId == null || auditId.isBlank()) {
                throw new IllegalArgumentException("audit ID required");
            }
            this.auditId = auditId;
        }

        @Override
        public int credit(int amount) {
            if (amount < 0) {
                throw new IllegalArgumentException("negative amount");
            }
            balance += amount;
            return balance;
        }

        @Override
        public int balance() {
            return balance;
        }

        @Override
        public String auditId() {
            return auditId;
        }
    }

    static final class PlainWallet implements Wallet {
        private int balance = 10;

        @Override
        public int credit(int amount) {
            if (amount < 0) {
                throw new IllegalArgumentException("negative amount");
            }
            balance += amount;
            return balance;
        }

        @Override
        public int balance() {
            return balance;
        }
    }

    static Wallet addAuditInterface(Wallet target, String id) {
        return (Wallet) Proxy.newProxyInstance(
                Wallet.class.getClassLoader(),
                new Class<?>[] { Wallet.class, Auditable.class },
                (proxy, method, arguments) -> {
                    if (method.getDeclaringClass() == Object.class) {
                        return switch (method.getName()) {
                            case "equals" -> proxy == arguments[0];
                            case "hashCode" -> System.identityHashCode(proxy);
                            case "toString" -> "AuditedWalletProxy";
                            default -> throw new UnsupportedOperationException(
                                    method.getName());
                        };
                    }
                    if (method.getDeclaringClass() == Auditable.class) {
                        return id;
                    }
                    try {
                        return method.invoke(target, arguments);
                    } catch (InvocationTargetException wrapped) {
                        throw wrapped.getCause();
                    }
                }
        );
    }

    static void client(Wallet wallet) {
        System.out.println("CLIENT credit=" + wallet.credit(5));
        System.out.println("CLIENT balance=" + wallet.balance());
    }

    public static void main(String[] args) {
        AuditedWallet direct = new DirectWallet("D-7");
        PlainWallet target = new PlainWallet();
        Wallet proxy = addAuditInterface(target, "P-8");

        System.out.println("DIRECT auditable=" + (direct instanceof Auditable));
        System.out.println("PROXY auditable=" + (proxy instanceof Auditable));
        System.out.println("TARGET auditable=" + (target instanceof Auditable));
        System.out.println("PROXY sameTarget=" + (proxy == target));
        System.out.println("PROXY concrete=" + (proxy instanceof PlainWallet));

        System.out.println("DIRECT id=" + direct.auditId());
        System.out.println("PROXY id=" + ((Auditable) proxy).auditId());
        client(direct);
        client(proxy);

        System.out.println("DIRECT finalBalance=" + direct.balance());
        System.out.println("TARGET finalBalance=" + target.balance());

        try {
            direct.credit(-1);
        } catch (IllegalArgumentException ex) {
            System.out.println("DIRECT error=" + ex.getMessage());
        }
        try {
            proxy.credit(-1);
        } catch (IllegalArgumentException ex) {
            System.out.println("PROXY error=" + ex.getMessage());
        }

        try {
            new DirectWallet("");
        } catch (IllegalArgumentException ex) {
            System.out.println("DIRECT invariant=" + ex.getMessage());
        }

        System.out.println("DIRECT classImplements="
                + Auditable.class.isAssignableFrom(DirectWallet.class));
        System.out.println("TARGET classImplements="
                + Auditable.class.isAssignableFrom(PlainWallet.class));
    }
}
~~~

Compile and run:

~~~bash
javac DirectTypeVsAspectDemo.java
java DirectTypeVsAspectDemo
~~~

**Expected stdout:**

~~~text
DIRECT auditable=true
PROXY auditable=true
TARGET auditable=false
PROXY sameTarget=false
PROXY concrete=false
DIRECT id=D-7
PROXY id=P-8
CLIENT credit=15
CLIENT balance=15
CLIENT credit=15
CLIENT balance=15
DIRECT finalBalance=15
TARGET finalBalance=15
DIRECT error=negative amount
PROXY error=negative amount
DIRECT invariant=audit ID required
DIRECT classImplements=true
TARGET classImplements=false
~~~

### 12.1. The key takeaway of the direct design

`DirectWallet` **implements `AuditedWallet`**. The compiler demands implementations for `auditId()`, `credit()`, and `balance()`; the constructor rejects blank IDs. A caller receiving only `AuditedWallet` can rely on that capability as a type contract.

No hidden registry holds a separate audit ID. Every call on the object directly reads the `auditId` property defined by the class, regardless of whether callers wrapped it in a proxy.

### 12.2. The key takeaway of the proxy

`proxy instanceof Auditable` is true, while `target instanceof Auditable` is false. `proxy` and `target` are different references; the runtime proxy is also not a `PlainWallet`. The audit ID `P-8` sits inside the handler's closure, not inside a field on `PlainWallet`.

If another module holds the original `target`, it cannot treat the target as `Auditable` as a guaranteed contract. This is why interface introduction via a wrapper cannot **automatically substitute** for editing the type when the domain requires every target to have an ID.

### 12.3. Why identical `credit` results do not prove identical designs?

Both `client(direct)` and `client(proxy)` print `credit=15, balance=15`; the `Wallet` interface is fulfilled on the tested calls. Yet the designs differ in:
- Compile-time type guarantee.
- Constructor invariant on audit ID.
- Reflection on the target class.
- Object identity/concrete assignability.
- Ownership of audit state.
- Ability for callers to bypass the proxy.

**Behavioral substitutability under `Wallet` does not equal structural equivalence of `AuditedWallet`.**

### 12.4. Why does the `credit(-1)` error stay right?

Target/direct implementations throw `IllegalArgumentException`. The proxy handler calls `Method.invoke`, catches `InvocationTargetException`, and rethrows the cause; callers see the exact exception type and message `negative amount`.

For a proxy to be considered compatible, it must preserve the **return type + semantics + error contract** of the original operations, not just add an auxiliary interface.

### 12.5. Why is the reflection at the end important?

`Auditable.class.isAssignableFrom(DirectWallet.class)` is true because the direct class implements the interface. `Auditable.class.isAssignableFrom(PlainWallet.class)` is false because the original class is unchanged.

A proxy is also a runtime class capable of implementing `Auditable`, yet it is a **different** generated class. If a weaving tool genuinely transforms the target artifact, reflection on the transformed target can differ; this demo does not test that.

### 12.6. Intentional limitations

- The demo is sequential; mutable `balance` is not thread-safe under concurrent calls.
- The handler is written for two non-overlapping interfaces; signature clashes require different handling.
- The proxy's audit ID is just an immutable closure, not a validation policy.
- The proxy does not intercept internal method calls of `PlainWallet` if the target calls itself.
- No persistence/serialization, transactions, or class bytecode weaving.
- Does not claim an interface proxy can implement arbitrary sealed interfaces; ordinary interfaces are used here.
- Does not use `AuditedWallet` as the proxy's type because the proxy is created implementing `Wallet,Auditable` rather than `AuditedWallet` directly. Two interfaces having enough methods structurally **do not** mean the object implements the subinterface `AuditedWallet` under Java's nominal typing. If the proxy should be `instanceof AuditedWallet`, that interface must be declared in the proxy interface list and its methods handled accordingly.

**Lesson from the code:** If the invariant "every issued wallet has an audit ID" is important, designing **factories returning `AuditedWallet`** is a tighter constraint than "any `Wallet` can be wrapped and cast when needed."

## 13. Which issues belong to the type, and which belong to the aspect?

One way to divide concrete requirements:

| Requirement | Initial choice | Reason |
| --- | --- | --- |
| Every `Invoice` must have a non-null `invoiceId`. | Edit type/constructor/schema. | Intrinsic invariant. |
| Every `Order` has `cancel()` with state transitions. | Edit domain method/service. | Business operation needing ownership. |
| Every public method has a duration metric. | Aspect/instrumentation. | Observational concern across many types. |
| Record trace ID per HTTP request. | Scoped context + instrumentation. | Per-operation, not per-entity state. |
| Add `Auditable` to 100 third-party objects. | Adapter/proxy, or ITD if tool fits. | Source uneditable; auxiliary capability. |
| Cache keyed by tenant and data type. | Explicit cache policy/adapter, aspect when verified. | Needs trusted scope and data semantics. |
| A `balance` field must stay consistent with the ledger. | Domain aggregate/state owner. | Do not create shadow state in an aspect. |
| Block unauthenticated access. | Trusted security boundary, optionally assisted by advice. | Mandatory policy, must not be bypassed. |
| Enforce unique order numbers in storage. | DB/domain consistency mechanism. | Aspect interception does not guarantee transactions/concurrency. |
| Record audit after successful commit. | Explicit transaction event/outbox/audit boundary. | After method return does not always equal after commit. |
| Every entity needs value equality. | Edit value type/equality design. | Core identity semantics. |
| Automatically add `debugLabel()` helper. | Utility/default method/decorator, consider aspect if very broad. | Avoid over-engineering. |

**Note:** These choices are starting points; domain conditions, legacy constraints, and tool support can alter the conclusion. What matters is articulating **why**.

## 14. API discoverability and developer experience

A method appearing directly in a class/interface is seen by the Java compiler, IDEs, static analyzers, documentation generators, and test doubles according to standard conventions.

A method introduced via AOP can still have good tooling support if the engine has compiler integration, yet will demand:
- Running the exact version of plugin/processor/weaver.
- Generated sources or class artifacts within the same build.
- Source-to-binary mappings.
- Consistent annotation metadata and scopes.
- Dependency locking and upgrade policies.
- Guides for debugging stack traces/transformed code.

### 14.1. What happens to someone new reading the code?

If a reader sees `invoice.approve()` in source, opens `Invoice`, finds no such method, and does not know the weaving config, comprehension cost rises. If the operation is important, placing it directly in the API can substantially improve maintainability.

### 14.2. Hidden coupling

An aspect introducing `getTenant()` to many classes can create implicit coupling: callers assume the type naturally has the capability, which only holds when the AOP module is enabled. When running unit tests on **unwoven** targets, code may fail to compile or throw.

If the capability is genuinely mandatory, document the dependency contract and consider editing the type/adapter instead of creating a hidden type requirement.

### 14.3. "Reducing boilerplate" is not the highest goal

Eliminating 20 copied getters helps, yet if it makes builds hard to reproduce and tests slow, the benefit may fall short. Conversely, a well-controlled code-generation/toolchain setup with structural introductions across thousands of types can bring major gains. Evaluate lifecycle cost, not just lines of code saved.

## 15. When source cannot be edited: priority order of options

Lacking permission to edit a class does not mean AOP is always the only solution.

### 15.1. Typed adapter, composition first

If a third-party `ExternalRecord` lacks `auditId()`, create:

~~~java
interface AuditedRecord {
    String auditId();
    ExternalRecord source();
}
~~~

Then build an adapter implementation holding a reference to the target and a validly issued ID. Callers receive `AuditedRecord` directly, without pretending the target class was modified. This is a typed API, clear to reflection, with a published unit of ownership.

### 15.2. Mixin/introduction when coverage is broad

If hundreds of types must share a capability and tools properly support standard introduction, consider a mixin:
- Does the tool support generated implementations for new methods?
- Is state instance-scoped or shared?
- Which concrete types are selected?
- Which runtimes/classloaders undergo transformation?
- Do reflection/serialization/compatibility need to see introduced members?
- What conflicts happen if a newer target version adds a colliding method itself?
- Does the consumer compile-time view receive the type?
- Can it be rolled back without breaking client binaries?

If the answers have solid evidence, AOP introduction can be the right choice.

### 15.3. External registry when metadata is not domain state

An ID -> metrics map / weak association can support tracing/correlation when the domain model should not be altered. Yet avoid retaining target objects via strong references in long-lived registries. Ensure eviction/cleanup, thread safety, cardinality budgets, and tenant isolation.

### 15.4. Bytecode weaving when no other choice exists

Weaving can fit an important structural concern whose source cannot be edited, yet requires:
- Controlling compile/load stages and classloaders.
- Tests against the real woven artifact.
- Versioning strategy when target libraries upgrade.
- Failure modes when transformation is not applied.
- Evaluation of security, legal/supportability, and toolchain ownership.

Do not use weaving merely to avoid an explicit wrapper if the wrapper already satisfies the API.

## 16. Source, binary, and behavioral compatibility when editing directly

"Editing the type directly" is never a zero-risk choice. Any class/interface change must be designed with versioning.

### 16.1. Source compatibility

Adding an abstract method to an interface can force existing implementors to write the new method on recompilation. Changing generic bounds or overloads can create ambiguity. Adding required constructor parameters prevents old code from compiling.

These are not always bad: compiler errors flagging where code must adapt can help **catch early** consumers out of compliance with the new contract, which is better than late failures caused by hidden introductions.

### 16.2. Binary compatibility

Not every source-compatible change is binary-compatible, and vice versa. For instance, altering method/field descriptors, return types, interface hierarchies, constructors, or class artifacts can affect linkage. Apply concrete Java binary compatibility rules and test binaries from older versions.

With weaving, specifically test the case where clients compile against a class with an introduced method while runtime loads the **unwoven** class: errors such as `NoSuchMethodError` can occur. Do not assume compile success guarantees deployment correctness.

### 16.3. Behavioral compatibility

Even when code compiles and links:
- Do results have the right domain meaning?
- Are `null` and `Optional.empty()` distinguished?
- Do exceptions have the right type/cause?
- Do side effects occur the exact right number of times?
- Are identity, equality, `hashCode`, and resource ownership right?
- Do async completion, cancellation, and streams uphold contracts?
- Are new fields initialized properly?

Both introduced members and directly edited methods require behavioral tests.

### 16.4. Migration plan

When changing schemas/models:
1. Add the new API or value object.
2. Design backfill/defaults for old data.
3. Update persistence/schemas and serializers.
4. Update callers in a staged rollout.
5. Add contract tests for old/new versions.
6. Deprecate old APIs once a migration path exists.
7. Keep rollback feasible if deployment is asynchronous.

If an introduction previously hid a missing property, migration also requires **extracting state from proxies/registries** back into the authoritative domain store, identifying conflicts and data that may be lost when wrappers expire.

## 17. Serialization, reflection, and data consistency

### 17.1. When fields are added to the model

Different serialization mechanisms read fields/getters/annotations differently. Adding a field directly can alter JSON/schema/Java serialization; do not assume every serializer stays automatically compatible. However, having the change **expressed in source and migrations** helps consumers notice earlier.

### 17.2. When fields live only in a proxy handler

`target.getClass().getDeclaredFields()` does not see handler fields. ORMs/serializers inspecting the target may skip persisting the new property. If the property needs persistence, an accessor on a wrapper is insufficient if the persistence layer still persists the raw target.

### 17.3. Reflection on generated vs transformed types

An interface proxy and target have different runtime classes. Source/bytecode weaving can produce artifacts containing new members, so reflection on the woven target can see them. Check **which object** and **which artifact**, not just the interface name.

### 17.4. Equality and identity

If a domain entity is a value object with ID-based equality, a separate proxy object can have incompatible `equals`/`hashCode`. If a map key swaps target for proxy, behavior can shift. When identity belongs to the domain contract, design it directly or keep a clear canonical adapter, rather than trying to fake reference equality with `equals()`: the `==` operator cannot be changed for two distinct objects.

## 18. Cases to avoid "using an aspect as a design fix"

### 18.1. Using advice to patch a null invariant

If `User.email` is promised non-null, do not wait for advice at `sendMail` to swap null with `"unknown"` to keep going. Validate at constructors/factories/domain boundaries and fix bad data. Advice is only an instrumentation point or auxiliary policy.

### 18.2. Generating status fields outside the aggregate

Putting `WorkflowState` in a singleton aspect map does not make that state the right domain source of truth. Two object wrappers or a direct target caller can observe different things.

### 18.3. Using pointcuts to compensate for missing formal interfaces

If every consumer needs `Closeable` semantics, put `close()`/ownership contracts on the abstraction or adapter. An advice "closing the resource at method end" can close too early if the method returns a stream/future needing the resource after return.

### 18.4. Using around advice to "add transactions" over fragmented boundaries

Transaction-like policies can be applied at crosscutting boundaries, yet transaction semantics depend on resource managers, propagation, commit/rollback, and async lifecycles. If core atomic-state invariants do not exist at a trusted layer, wrapping one method in around advice does not prove a valid transaction.

### 18.5. "Fixing errors" with fallback default values

A method returns `int`, and the aspect catches all exceptions and `return 0`; code still matches the primitive type yet turns a storage failure into "count succeeded as 0." Fix the error model/typed result or publish an explicit fallback policy instead of masking failures.

### 18.6. Letting an aspect retry a non-idempotent command

A payment command can commit before timing out; retrying can duplicate side effects even if the caller eventually receives `OK`. Fix the operation contract/idempotency or establish a trusted retry boundary, rather than treating retries as a mere aspect option.

### 18.7. Attaching per-request properties to per-target aspect state

A singleton target handles many concurrent requests; mutable `aspect.currentTraceId` fields can be overwritten. If the concern is per-request, use properly scoped per-invocation/task context; do not modify domain types to hold the current trace ID.

### 18.8. Testing only proxies while ignoring direct calls and self-invocation

A proxy interceptor may miss `this.internalMethod()`. If a validation/security invariant must run on every internal path, fix the domain/trusted boundary instead of trusting every join point to pass through the handler.

## 19. Practical decision workflow ready to apply

### Step 1 — Determine whether the capability is a domain contract

Write one sentence:

> "Every instance of type X must ___, even without instrumentation or proxies."

If you can fill in a non-optional invariant, lean toward **editing the type, API, or domain owner directly**.

### Step 2 — Identify consumers using the capability

Who needs it?
- Compilers of other modules?
- Serializers/ORMs?
- External APIs?
- Clients holding only interfaces?
- Reflection/annotations?
- A logger or profiler?
- A security boundary?

If many formal consumers need the contract, explicit interfaces are usually more helpful than hidden introductions.

### Step 3 — Ask who owns the data and lifecycle

What state does the capability have?
- Persistent domain field?
- Per-target transient metadata?
- Per-proxy handler state?
- Per-invocation timestamp?
- Shared metrics counter?
- External resource?

Wrong state ownership can be riskier than writing a few extra lines in the domain type.

### Step 4 — Check source-edit permissions and technical constraints

- Can the target class/interface source be edited?
- Does the type belong to a vendor/legacy binary?
- Is the class `final`/`record`/sealed?
- How far does the tool support structural introductions?
- Do compiler and runtime both see the introduced API?
- Are there multiple classloaders, AOT/native, or hot reload?

Do not make AOP decisions before knowing these conditions.

### Step 5 — Determine the degree of behavioral change

- Observation only?
- Adds methods callable by callers?
- Alters results/exceptions?
- Short-circuits/caches?
- Retries causing the target to execute multiple times?
- Effects on concurrency, resource lifetime, or transactions?

If altering domain semantics, require explicit contracts and tests at the appropriate owner.

### Step 6 — Compare lifecycle costs

Qualitatively estimate:
- Boilerplate lines reduced.
- Toolchain/deployment complexity added.
- Debuggability/IDE support.
- Performance overhead.
- Test matrix.
- Risk on library version upgrades.
- Number of affected types/join points.
- Rollback compatibility.

### Step 7 — Pick the simplest option preserving the contract

A useful consideration order, **not a mandatory law**:

1. **Edit type/domain boundary directly** if this is a core contract and source is available.
2. **Composition/adapter** if source cannot be edited or to isolate integrations.
3. **Advice** for crosscutting concerns on existing join points.
4. **Structural introduction/weaving** if a capability genuinely needs uniform application across many types and the toolchain supports it consistently.

Choose by root cause, not by "which tool happens to be handy."

## 20. Scorecard for reviewing an architectural decision

Answer Yes/No or Degree for each criterion with evidence:

| Criterion | Favors direct editing | Favors aspect/introduction |
| --- | --- | --- |
| Is the property a domain invariant? | Yes. | No / auxiliary metadata. |
| Must the compiler ensure every instance has the capability? | Yes. | No, scoped wrappers only. |
| Does it need official persistence/serialization? | Yes. | Temporary telemetry only. |
| Do many consumers need to call the member directly? | Yes. | Instrumentation modules only. |
| Must invariants hold on every call path? | Yes. | Verified interception suffices. |
| Is target source owned by the team? | Yes. | No, third-party. |
| Does the concern span hundreds of unrelated types? | Possible, requires thought. | Can be a strong fit. |
| Does it involve multi-step state, transactions, complex lifecycles? | Prefer explicit owner. | Only if tool/owner has clear contract. |
| Does depending on weaving toolchains raise risk? | Prefer source/API. | Use only when payoff is large enough. |
| Is behavior purely observational with minimal state? | Editing type not required. | Very well suited. |
| Can capability be cleanly expressed as a typed adapter? | Adapter may be better. | Introduction not mandatory. |
| Must multiple proxies of one target share the same state? | Domain/shared authoritative owner. | Per-target association if tightly controlled. |

### 20.1. Do not add scores mechanically

A "must not be bypassed" security invariant can outweigh ten items on performance or boilerplate. A scorecard is a discussion tool, not a formula to pick frameworks automatically.

### 20.2. Decision examples

"Add `Currency currency()` to every money value" — this is likely a core property of **Money** tied to arithmetic. Edit the value object/API instead of putting currency into aspect state.

"Attach sanitized trace baggage to method calls in a workflow" — per-flow metadata, widely applied, usually shouldn't modify every domain type; use appropriate context/instrumentation.

"Attach `Tagged` to objects of an uneditable library in a debug environment" — typed decorator/proxy or introduction is practical, provided docs clarify that the wrapper owns the tag.

## 21. Testing matrix before deciding and after implementation

### 21.1. If editing the type directly

- Constructors/factories reject invalid state.
- Every implementation of the interface satisfies the contract.
- State-transition invariants hold on success/error.
- Compile-time tests for consumer APIs.
- Legacy data migration/serialization compatibility.
- Multithreaded usage obeys the thread-safety contract.
- Value equality/`hashCode`/identity semantics are clear.
- Async/lazy-result APIs preserve ownership.
- Rollback/deprecation plan and versioning.

### 21.2. If using adapter/proxy/introduction

- `proxy instanceof IntroducedInterface` is true when published.
- `target instanceof IntroducedInterface` is true or false **per the real mechanism**, no guessing.
- Original operations preserve results/errors/side effects.
- Introduced operations have implementations and initialization.
- Two proxies, one target: per-proxy vs per-target state matches requirements.
- Direct target calls follow valid policy if bypassing the proxy.
- Are self-invocations covered by the interceptor?
- Reflection `getClass()`/`getDeclaredMethods()` matches the artifact.
- Source compilers see introduced methods when needed.
- Runtime classloader loads the right transformed binary.
- Conflicts, overloads, generics erasure, and sealed/`final` restrictions are tested.
- Serialization schemas and resource cleanup are valid.
- Concurrent state does not race; shutdown/async completion is right.
- Security policies do not rely on unverified marker interfaces.

### 21.3. If using advice for a crosscutting concern

- Pointcuts actually select the intended occurrences.
- Advice ordering is declared and verified.
- Short-circuits do not skip mandatory policies.
- Return/exception transparency or transformation is documented.
- Logging/metrics failures do not mask target failures if best-effort.
- `ThreadLocal` restored/removed on success/error.
- Retry budget/idempotency/timeout are right.
- Async stage completion is observed at the right time.
- Context/registries do not retain args/results/targets indefinitely.
- Performance overhead and p99 measured under load.

### 21.4. Golden-path tests are not enough

A proxy can pass `credit(5)` while failing `credit(-1)`; an adapter can work for one instance while failing when two wrappers wrap the same target; a weaver can work in the IDE yet be missing in production. Negative paths are the proof of architectural correctness.

## 22. Common misconceptions

**"If the tool supports introductions, always use them instead of editing classes."** No. Technical capability does not replace decisions about domain contracts.

**"Editing classes directly violates the spirit of AOP."** No. AOP complements organizing cross-cutting concerns; it does not aim to replace all domain/API design.

**"An interface proxy adding a capability means the original target implements it."** Not with JDK delegating proxies.

**"A per-proxy field is a per-target field."** Not if two wrappers on the same target hold two independent states.

**"Editing source is always easy and needs no migration."** No. API/schema/versioning can cause breaking changes.

**"An introduced method missing from class source is still seen by all compilers."** No. Depends on compiler/weaver/build artifacts.

**"A new method can overload solely by a different return type."** Not in standard Java source.

**"`final` classes forbid all proxies and all AOP."** No. `final` forbids Java subclassing, not wrapping via interfaces or valid instrumentation.

**"Aspects are a good place to store domain state because they span many classes."** Not if they create a second source of truth or wrong lifecycles.

**"Having `instanceof Auditable` grants callers permission to audit/reset."** No. Type capability does not replace authorization.

**"Complete logging equals enforcing persistent business auditing."** No. Logging, transaction commits, and audit persistence are different events.

**"Advice priority alone controls all direct calls too."** No. Ordering does not fix proxy bypass.

**"A proxy with the same API has the same identity/equality/class."** Not by default.

**"A valid return type proves the postcondition."** No; results and side effects must be correct.

**"Retries only make code more fault-tolerant."** They can duplicate side effects; domain idempotency is required.

**"The cost of introduction is only runtime CPU."** There are also build, security, migration, classloader, debugging, testing, and operational costs.

**"Putting `traceId` into every domain entity is clearer than a scoped context."** Not when `traceId` belongs to the invocation, not the entity.

**"Moving everything to aspects makes types smaller and therefore better."** Types that are small because they lack invariants can be **poorly clarified designs**, not clean designs.

## 23. Practice exercises with solutions

### Exercise 1 — Order status

Every `Order` must preserve committed status and check transitions `NEW -> PAID -> SHIPPED`. Should the field live in an aspect or the domain type?

**Answer:** Favor editing the domain state machine/type directly or an authoritative owner, because status is a business invariant. Advice can observe transitions.

### Exercise 2 — Trace ID

A request reads dozens of domain objects; trace ID must be attached to logs for each call. Should `traceId` be added to every entity?

**Answer:** Not by default. Trace ID belongs to the logical operation; use a scoped context and properly propagated/cleaned instrumentation.

### Exercise 3 — Uneditable library

A third-party `Reader` needs `Tagged` capability solely for diagnostic tools. Which approaches can be used?

**Answer:** A typed adapter/JDK interface proxy implementing `Tagged`, or an introduction if tools fit. Document whether tags belong to wrappers or target associations.

### Exercise 4 — Two wrappers, one target

P1 and P2 both wrap target T; each handler has an `auditId` field. P1 returns A, P2 returns B. If `auditId` must be a persistent identifier of T, what went wrong?

**Answer:** State owner has the wrong scope. An authoritative source keyed to T or part of the domain API is needed, not per-proxy.

### Exercise 5 — Compiler guarantee

A `getCurrency()` method is added solely via a runtime proxy, yet every consumer holding a `Money` variable needs to call it. What is missing?

**Answer:** A compile-time type contract; edit the `Money` interface/value object or return a published typed adapter.

### Exercise 6 — Retrying `charge`

An aspect automatically retries `charge()` after a timeout when the first attempt may already have committed. The caller eventually gets `OK`. Is it safe just because the return type matches?

**Answer:** No. Idempotency/transaction policies are needed because side effects can be duplicated.

### Exercise 7 — Record

Every `Money` record needs a mandatory `currency`. Should currency be kept in an external aspect map?

**Answer:** If currency belongs to the monetary value, favor editing record components/schema and migration, enforcing invariants in constructors/factories.

### Exercise 8 — Sealed interface

A sealed hierarchy permits only two implementations. Can a runtime proxy be created to implement that interface without considering permitted subtypes?

**Answer:** No. Java sealed type rules apply; examine hierarchy design and runtime/tool capabilities.

### Exercise 9 — Reflection

The proxy has `auditId()`, yet `target.getClass().getDeclaredMethods()` does not see that method. Is this an introduction bug?

**Answer:** No if the goal is interface introduction on a proxy. It would be a broken expectation if documentation had promised fields/methods woven into the target class.

### Exercise 10 — A small helper

Only one class needs a pure `displayName()` method. Should a structural weaving pipeline be set up?

**Answer:** Usually no. A direct method, utility, or decorator is simpler and easier to maintain.

### Exercise 11 — Auth policy

A new proxy has a public `resetState()`, and currently any caller holding the proxy can invoke it. What is needed?

**Answer:** Authorization/validation at trusted boundaries and negative tests; a marker interface is not a permission.

### Exercise 12 — Compiler sees method while runtime lacks it

Client compiles against the woven artifact, while deployment loads the unwoven binary. What problems can appear?

**Answer:** Linkage/cast/behavior errors depending on call sites, such as `NoSuchMethodError`. Synchronize artifacts/toolchain and test the production bundle.

### Exercise 13 — Async stream

An introduced method returns `Stream<Row>`. Advice closes the resource in `finally` upon method return. Why can this fail?

**Answer:** Streams can be lazy and unconsumed by the caller; resource ownership must live until the stream/caller closes per contract.

### Exercise 14 — Concurrent state

An introduced field `int accesses` increments via `++` on a singleton target called by 100 threads. Does per-target guarantee correctness?

**Answer:** No; the same target is still shared across threads. Use appropriate atomics/synchronization.

### Exercise 15 — Source editable across many classes

200 domain classes all need `toAuditLabel()`. Should introduction be used by default?

**Answer:** Not enough data yet. If the label is auxiliary and uniform, a mixin/introduction/utility may fit; if each type has different semantics and exposed APIs, a typed interface with implementations or adapters may be clearer. Evaluate toolchain and test costs.

## 24. Final checklist before deciding

1. **Contract:** Is the new capability intrinsic to the type/domain?
2. **Invariant:** Must it hold for every target, including direct calls?
3. **Identity:** Does the property belong to target, wrapper, or invocation?
4. **State owner:** Is there a single source of truth?
5. **Compiler:** Do consumers need to see the new API at compile time?
6. **Source control:** Do we have permission to edit the target class/interface?
7. **Scope:** Does the concern apply to a few types or hundreds of join points?
8. **Tool support:** Does the engine have real method/field/interface introduction or advice only?
9. **Mechanism:** Proxy, decorator, generated subclass, or woven target artifact?
10. **Class constraints:** `final`, record, sealed, constructors, modules?
11. **Conflicts:** Existing methods/fields, generics erasure, default methods?
12. **API:** Is there a simpler interface/adapter/value object alternative?
13. **Contracts:** Are returns/errors/side effects preserved?
14. **Security:** Can trusted boundaries and authorization be bypassed?
15. **Concurrency:** Are shared/per-target states thread-safe with proper visibility?
16. **Async:** Are task completion/streams/resource lifecycles clear?
17. **Persistence:** Does new state need storage, backfill, and schema migration?
18. **Reflection:** Do consumers/tools see the right classes and annotations?
19. **Binary:** Does client runtime load the right transformed artifact?
20. **Build:** Is the toolchain stable, version-locked, debuggable?
21. **Tests:** Are there contract tests for direct target, wrapper, woven, and negative paths?
22. **Observability:** Are metrics/trace IDs placed in the right scope?
23. **Performance:** Contention, allocations, memory retention, p99?
24. **Maintenance:** Can source readers find important behavior?
25. **Rollback:** Can we roll back without breaking clients depending on introduced members?

## Conclusion

**When a capability is a core domain contract, must be compiler-verified, guards invariants on every call path, or carries important state/persistence/lifecycle, prefer editing the type, interface, value object, or business owner directly.** This turns requirements into explicit conditions seen by callers, IDEs, and tests, rather than a hidden dependency on aspect configuration.

**When a requirement is a cross-cutting concern, applies broadly across many types, does not distort core semantics, and interception coverage is verified, AOP can reduce duplication and isolate instrumentation very effectively.** For uneditable libraries, adapters/proxies/introductions are pragmatic options, provided you clearly state whether capabilities live on wrappers or woven classes, who owns state, at which stage clients see APIs, and have appropriate cleanup/compatibility mechanisms.

Never equate **"can be added via an aspect"** with **"should be added via an aspect."** Good architecture places **business contracts where they are easiest to see and verify**, and uses Aspect/AOP to supply genuinely cross-cutting concerns — rather than papering over a type model that needs fixing.