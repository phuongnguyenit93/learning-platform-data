# Inter-Type Declarations (ITD) in Supporting AOP Models

## 1. What is an inter-type declaration?

In **Aspect-Oriented Programming (AOP)**, an *aspect* modularizes concerns that cut across multiple components. We commonly know AOP through **pointcuts** and **advice**: a pointcut selects **join points**; advice executes behavior before, after, or around those points.

An **inter-type declaration (ITD)** is another mechanism: an aspect can **describe structural extensions of other types**. When supported by the AOP model/tool, a declaration inside an aspect can become a member or type relationship of another class/interface after being processed by an appropriate compiler or weaver.

Those structural changes can include:

- Adding a **field** to a target type.
- Adding a **method** to a target type.
- Adding a **constructor** to a target class, subject to tool constraints.
- Declaring that the target type **implements** an additional interface.
- Declaring that the target type **extends** a valid superclass, if the language model supports it and it does not violate the type system.

**Not every AOP system has ITD.** An engine that only supports proxies/advice on method calls may **not be able to alter actual Java class structure**. Therefore, the phrase "in supporting AOP models" carries weight: you must verify whether the tool supports **structural/static crosscutting**, the weaving form, and corresponding Java/runtime limits.

Intuitive example:

```text
Before ITD:

Order
  + id()
  + submit()

After a tool supporting ITD processes successfully:

Order
  + id()
  + submit()
  + auditCount()          [introduced method]
  + auditMarks            [introduced field]
  implements Auditable    [introduced parent interface]
```

This is a structural description; **it does not mean the original `Order.java` source must be edited directly**, though the artifact used for compilation/loading/execution may have to be successfully **woven**.

## 2. Distinguishing ITD from advice: two dimensions of crosscutting

| Question | Advice (dynamic crosscutting) | Inter-type declaration (structural/static crosscutting) |
| --- | --- | --- |
| What does it intervene in? | Execution path at join points | Structure of the target type |
| Adds a new method to the API? | Not automatically | Possible, if supported |
| Adds a separate field per instance? | Not automatically | Possible with introduced instance fields |
| Adds an `implements` interface relation? | Not automatically | Possible with supporting declarations |
| Changes behavior of an existing method? | Possible via before/after/around | Indirectly possible via new methods/hierarchy, not the same mechanism |
| Depends on call path going through a proxy? | With proxy-based advice: usually yes | With ITD woven into a class: member existence does not require callers to go through a proxy |
| When checked? | Matching/dispatch at compile/load/runtime depending on model | Type and structure usually constrained at compile/weave/load |
| Main risks | Ordering bugs, bypass, exceptions, side effects | Signature collisions, hierarchy, binary compatibility, initialization, access |

**Advice is not implicitly ITD.** An around advice can return a different value or execute extra logic, but **does not turn the object into a subtype of a new interface** merely by wrapping a method.

**ITD is not implicitly advice.** Adding an `auditCount()` method does not mean every call to `submit()` automatically increments the count. If the count must increment when a join point occurs, you can combine ITD with advice or place the update logic in the appropriate method.

## 3. When should ITD be considered?

Some reasonable use cases:

1. **Attaching a role to existing types:** multiple classes have no business parent-child relationship yet can all play the role of `Auditable`, `Identifiable`, or `Observable`.
2. **Adding shared behavior with per-instance state:** e.g., adding an audit counter to a group of classes when the system owns the weaving scope.
3. **Extending a legacy API you manage** without inserting the same code snippet into many classes.
4. **Building a statically typed mixin/role:** consumers can operate through the introduced interface after proper compilation.
5. **Isolating crosscutting capabilities into one module:** e.g., observational state, a diagnostic helper interface, or debug capabilities for selected objects.

Be cautious with ideas like:

- Adding hidden data to objects beyond their original purpose.
- Changing parent classes en masse.
- Attaching `Serializable` without designing object graph invariants.
- Adding overloads resembling vendor APIs that may alter overload resolution.
- Introducing a method just to avoid refactoring an interface that the application itself should design.
- Using ITD to unlock classes intentionally restricted by the Java type system.

**Choose ITD when the structural modularization benefit is large enough and build, weaving, compatibility, and ownership can be managed.** Do not use it merely for shorter syntax.

## 4. Prerequisites: not every engine supports it

Before using it, ask:

- Does the AOP tool allow **declaring members on other types**, or does it only support interception?
- Does it support adding **fields/methods/constructors**, or only adding interfaces?
- Does it support `declare parents ... implements` / `extends`?
- Is the extension applied at **source compile-time**, **binary weaving**, **load-time**, or otherwise?
- Do consumers wanting to call the new member need to be compiled against the woven artifact or compiled separately per the engine's instructions?
- Do the compiler/IDE understand ITD syntax and symbols?
- Will the runtime classloader/module permit defining and loading the class after transformation?
- Are there unsupported types such as `final`/`sealed`/record, JDK system classes, native types, or classes in locked modules?
- Is there a way to inspect the real class after weaving and roll back on failure?

The material and examples below use **AspectJ** as **a language that supports ITD** to show concrete syntax. Other AOP systems may use annotations, mixin metadata, compiler transforms, or have no equivalent capability.

## 5. Concepts of "target type" and "declaring aspect"

In a declaration such as:

```java
public int Order.auditCount() {
    return 0;
}
```

this snippet is **AspectJ-specific inter-type method syntax**, not a valid method declaration inside an ordinary Java class.

Two roles:

- **Declaring aspect:** the module containing the declaration, e.g., `AuditFeature`.
- **Target type:** the type receiving the member when woven, e.g., `Order`.

When successfully deployed, users can view that member as a capability of `Order` per the tool's access and compile visibility rules. However, ITD access permissions are not necessarily identical to manually inserting a `private` line into the target class; you must check the ITD language's visibility semantics.

### 5.1. Receiver `this` inside an introduced method

Under AspectJ semantics, inside the body of an **inter-type instance method**, `this` refers to **the target-type object executing the method**, not the instance of the declaring aspect.

Example:

```java
public String Order.describe() {
    return "Order:" + this.id();
}
```

This is an AspectJ-specific ITD fragment; `id()` is assumed to be an appropriate method on `Order`. If you need to access the aspect's own state, use the appropriate aspect-reference mechanism; do not assume `this` here is the aspect instance.

## 6. Introducing a new method

Inter-type methods are useful when wanting a public role to have new behavior:

```java
public int Order.auditCount() {
    return 0;
}
```

Statement: the `Order` type gains a public method returning `int`.

However, production needs to understand:

- Does the method collide with an existing method of the same signature?
- Does it override or conflict with an inherited method?
- Does it alter overload resolution when methods with the same name exist?
- If the new method accesses an introduced field, is the field initialized properly?
- What is the contract of the new method when target state changes?
- Is the method visible to consumers at compile time?

### 6.1. Difference from a wrapper method

A wrapper `OrderView.auditCount()` is a method belonging to the **wrapper**, and does not turn `Order` into an object with that method. If the API requires the real object to have the added member, a wrapper cannot be promoted as ITD.

### 6.2. Generic methods and overloads

Some ITD languages support generic introduced methods. For instance, AspectJ documentation describes adding a generic method to a type using syntax with type parameters before the return type.

When bringing generics in, check:

- Type parameter bounds.
- Java erasure and bridge methods.
- Overloads with existing generic/covariant-return methods.
- Declared checked exceptions.
- Source and binary compatibility.
- IDE/compiler recognition of the woven type signature.

Do not assume a method with a different name definitely avoids conflict if the **erased signature** collides.

## 7. Introducing a field: real target state or aspect state?

AspectJ syntax example:

```java
private int Order.auditMarks = 0;
```

This is an **inter-type instance field** in the AspectJ model: each target instance supports the introduced state. It is **not** a singleton variable on the aspect.

Comparison:

```text
Aspect-wide counter:
  one count shared by aspect instance, depending on aspect lifecycle

Introduced instance field:
  each Order instance has its own auditMarks state
```

Case with multiple objects:

```text
Order A: auditMarks=1
Order B: auditMarks=3
Order C: auditMarks=0
```

This is an example of values after independent updates, not execution output.

### 7.1. Access modifiers of an introduced field

Per AspectJ semantics, `private` on an inter-type member means **private to the declaring aspect**, which differs from directly inserting a `private` field into the target's source.

- Code inside the aspect can access the appropriate private ITD.
- Ordinary target code does not automatically have permission to see the private-to-aspect member.
- A public introduced member can become a widely visible part of the API.
- Package/default visibility attaches to the aspect's package per tool rules, not by default the target's package.
- Per the relevant AspectJ language specification, **there is no protected inter-type member** with the same semantics as introduced public/private/default.

Read the exact access specification of the compiler in use; do not equate it with Java source members.

### 7.2. Field initialization and side effects

An inter-type field initializer can run during the object creation lifecycle. Per published AspectJ semantics, initializers of introduced fields run before class-local initializers in the target.

This has consequences:

- An introduced field may not yet see expected target values.
- Initialization order depends on hierarchy and compilation/weaving.
- Do not indiscriminately perform I/O or call overridable methods in initializers.
- Do not treat adding a field to an object as a change with no lifecycle impact.

Especially with **serialization**, object layout and new state can alter how objects are saved/restored; the specific serialization contract must be reviewed.

## 8. Introducing a constructor

In AspectJ there is an ITD declaration form for constructors:

```java
public Point.new(int x, int y) {
    this.x = x;
    this.y = y;
}
```

This is a **tool-specific illustrative fragment**, assuming `Point` permits the corresponding accesses and the compiler accepts constructor constraints; it is not Java code directly runnable with `javac`.

AspectJ documentation describes an introduced constructor as making the target type support an additional constructor, with several important limitations:

- Cannot introduce a constructor onto an interface.
- Can conflict with a compiler-generated implicit constructor.
- **An inter-type constructor cannot assign values to `final` variables declared in the target type**, per AspectJ restrictions.
- Must still obey constructor chaining and applicable initialization rules.
- Constructor side effects/lifecycle must not be ignored.

### 8.1. The default constructor trap

A Java class that declares no constructor has an **implicit no-arg constructor** in many cases. Adding an ITD no-arg constructor is not guaranteed to be "adding a new one because the source didn't write any constructor"; it can collide with the implicit constructor.

### 8.2. Do not "patch" class invariants with an arbitrary constructor

If the target has final fields, mandatory validation, or specific factory requirements, an introduced constructor does not automatically guarantee those invariants. Adding a constructor is a **change to the public construction contract** and requires code review equivalent to writing a constructor in the class.

## 9. Introducing an `implements` interface relationship

One of the clearest applications is **role introduction**.

AspectJ example:

```java
declare parents: Order implements Auditable;
```

Meaning: the `Order` type is declared to implement `Auditable` in the woven model. Naturally, the interface contract must be fulfilled: methods already exist on the target or are brought in via ITD (per compiler rules).

This is a **type relationship** change, not merely adding a wrapper object holding `Order`.

### 9.1. Difference from Java dynamic proxy

JDK dynamic proxy can create an instance implementing the `Auditable` interface and holding `Order` as target, but **the original `Order` class does not thereby implement `Auditable`**.

```text
ITD role:
  Order class (woven) implements Auditable
  order instanceof Auditable -> can be true

Interface proxy:
  proxy implements Auditable
  original order instanceof Auditable -> unchanged
```

Do not deduce `instanceof` results solely from "AOP is installed"; you must know which class was woven, which object is in use, and which loader defined the type.

### 9.2. Role of the interface in the contract

Prefer an interface with **business meaning** and clear methods:

```java
public interface Auditable {
    void markAudited();
    int auditCount();
}
```

This is valid Java source when saved in `Auditable.java`. ITD can make the target type satisfy that contract. Do not add an empty marker interface just to ease casting without practical semantics.

## 10. Introducing an `extends` class relationship

Some ITD languages, such as AspectJ, have the form:

```java
declare parents: SomeType extends NewBaseType;
```

This is **AOP-language-specific syntax**, not a valid Java statement inside an ordinary class body.

Changing a superclass is usually riskier than adding an interface because a Java class already has an inheritance chain and constructors/behavior depending on its superclass.

You must verify:

- Are target and base class compatible in the type system?
- Is the target a `final`/record/sealed hierarchy that is restricted?
- Does it lose/overlap existing superclass contracts?
- Is the constructor chain still valid?
- Are there inherited field/method, overload, or override conflicts?
- Do serialization, `equals`/`hashCode`, and lifecycle depend on the old superclass?
- Do classloaders, module boundaries, and binary references accept the post-weaving hierarchy?

**Do not treat `declare parents ... extends` as an arbitrary, unconditional superclass replacement.** A serious compiler/weaver must enforce many constraints.

## 11. Complete ITD example in AspectJ (not pure Java)

This section shows a **true structural crosscutting** approach: the `Order` class does not declare `Auditable` itself, while the aspect adds a field, methods, and the `implements` relationship.

**File `Order.java`:**

```java
public class Order {
    private final String id;

    public Order(String id) {
        this.id = id;
    }

    public String id() {
        return id;
    }
}
```

**File `Auditable.java`:**

```java
public interface Auditable {
    void markAudited();
    int auditCount();
}
```

**File `AuditIntroduction.aj` – AspectJ syntax:**

```java
public aspect AuditIntroduction {
    declare parents: Order implements Auditable;

    private int Order.auditMarks = 0;

    public void Order.markAudited() {
        auditMarks++;
    }

    public int Order.auditCount() {
        return auditMarks;
    }
}
```

**File `Demo.java`:**

```java
public class Demo {
    public static void main(String[] args) {
        Order order = new Order("A-1");
        Auditable audit = (Auditable) order;

        System.out.println("id:" + order.id());
        System.out.println("start:" + audit.auditCount());

        audit.markAudited();
        audit.markAudited();

        System.out.println("after:" + audit.auditCount());
        System.out.println("same:" + (order == audit));
    }
}
```

### 11.1. What to observe

- `Order` in source does not write `implements Auditable`.
- `AuditIntroduction` declares the `implements` relationship.
- The aspect introduces `auditMarks` as state attached to each `Order` instance.
- The aspect introduces two methods matching the `Auditable` contract onto the target.
- `Demo` casts the `order` instance itself to `Auditable`; no separate wrapper is created.
- `same:true` illustrates that the interface reference and class reference point to the same object.

### 11.2. Required compilation tools

You cannot compile `AuditIntroduction.aj` with plain `javac`. You need an **AspectJ compiler/weaver supporting Java 17 source/target** along with the appropriate runtime, and must include the relevant classes in the compile/weave scope.

Example **reference commands**, tool-version dependent:

```bash
ajc -17 -d out Order.java Auditable.java AuditIntroduction.aj Demo.java
java -cp "out:<path-to-aspectjrt.jar>" Demo
```

The second command illustrates a classpath on OSes using `:` as separator. On Windows, use `;` between entries. The path to `aspectjrt.jar` must be replaced with the actual path of the installed tool version. If using a build tool, configure the Java source level and weave classes per the toolchain's official documentation.

**Do not treat the commands above as standalone commands runnable on a machine with only a JDK installed.** `ajc` and the appropriate AspectJ runtime are required. Flag names/source levels must be verified against the actual compiler version; older compiler versions may not support Java 17.

With proper toolchain and weaving, **expected logical output**:

```text
id:A-1
start:0
after:2
same:true
```

This is the result according to the semantics of the illustrative program, not evidence that every AspectJ version/build configuration was executed and tested here.

### 11.3. Why is this ITD rather than advice?

The example has no `before`, `after`, or `around`. It performs **structural changes**:

1. A new `implements` relationship.
2. A new instance field.
3. Two new instance methods.

There is no rule automatically incrementing the counter when `Order.id()` is called. Only `markAudited()` actively increments the counter. To increment automatically at a join point, appropriate advice logic or modifying selected method bodies is required.

## 12. Standalone Java 17: distinguishing adapter/proxy from real type modification

Because a Java lesson needs a runnable program even without an AOP compiler, the following example uses **pure Java 17** to compare:

- An **adapter** implementing the interface and **holding another target**.
- A **subclass explicitly written in Java source** having a subtype relationship with the target.
- ITD, if present, would add capabilities to the original type per its own weaving model; the Java program below **does not perform ITD**.

Create the file `StructureVsWrapperDemo.java`:

```java
public class StructureVsWrapperDemo {
    interface Auditable {
        void markAudited();
        int auditCount();
    }

    static class Order {
        private final String id;

        Order(String id) {
            this.id = id;
        }

        String id() {
            return id;
        }
    }

    static final class OrderAdapter implements Auditable {
        private final Order target;
        private int marks;

        OrderAdapter(Order target) {
            this.target = target;
        }

        @Override
        public void markAudited() {
            marks++;
        }

        @Override
        public int auditCount() {
            return marks;
        }

        Order target() {
            return target;
        }
    }

    static final class ExtendedOrder extends Order
            implements Auditable {
        private int marks;

        ExtendedOrder(String id) {
            super(id);
        }

        @Override
        public void markAudited() {
            marks++;
        }

        @Override
        public int auditCount() {
            return marks;
        }
    }

    public static void main(String[] args) {
        Order raw = new Order("A-1");
        OrderAdapter adapter = new OrderAdapter(raw);

        System.out.println("raw:type:" + raw.getClass().getSimpleName());
        System.out.println("raw:auditable:" + (raw instanceof Auditable));
        System.out.println("adapter:type:"
                + adapter.getClass().getSimpleName());
        System.out.println("adapter:same-target:"
                + (adapter.target() == raw));

        adapter.markAudited();
        System.out.println("adapter:count:" + adapter.auditCount());
        System.out.println("raw:still:"
                + (raw instanceof Auditable));

        Order extended = new ExtendedOrder("B-2");
        System.out.println("extended:type:"
                + extended.getClass().getSimpleName());
        System.out.println("extended:auditable:"
                + (extended instanceof Auditable));

        Auditable role = (Auditable) extended;
        role.markAudited();
        role.markAudited();
        System.out.println("extended:count:" + role.auditCount());
        System.out.println("extended:same-reference:"
                + (extended == role));
    }
}
```

Compile/run with only JDK 17:

```bash
javac StructureVsWrapperDemo.java
java StructureVsWrapperDemo
```

**Deterministic stdout:**

```text
raw:type:Order
raw:auditable:false
adapter:type:OrderAdapter
adapter:same-target:true
adapter:count:1
raw:still:false
extended:type:ExtendedOrder
extended:auditable:true
extended:count:2
extended:same-reference:true
```

### 12.1. Meaning of `raw:still:false`

Creating `new OrderAdapter(raw)` **does not modify the `Order` type** and does not make the `raw` instance implement the interface. Only the adapter implements the interface and holds a reference to `raw`.

This is the key difference between **wrapper/delegation** and **structural introduction**.

### 12.2. Meaning of `extended:auditable:true`

`ExtendedOrder` is declared in Java source as `implements Auditable`, so it is a subtype. However, the original `Order` still does not become `Auditable`.

A successful ITD can make `Order` itself satisfy the interface after weaving, without editing `Order.java` source.

### 12.3. Do not use a pure Java example to "prove" an ITD engine's behavior

Pure Java lacks syntax like `public void Order.markAudited()`. The program compares **similar alternative mechanisms** in terms of object/type usage, but performs no class file transformation. To test real ITD, you must build, weave, and run the previous section's example with the appropriate tool.

## 13. Shared roles across multiple classes via interfaces

Suppose three types `Point`, `Line`, and `Shape` need the `HasLabel` capability without sharing a suitable superclass.

Some ITD languages allow:

1. Declaring an interface to serve as the role.
2. Declaring multiple target types implementing the interface.
3. Introducing shared fields/methods onto the role interface via the tool's ITD mechanism.

In AspectJ, documentation illustrates a marker interface introduced onto multiple targets, then introducing fields/methods onto that interface:

```java
aspect LabelFeature {
    private interface HasLabel {}

    declare parents: (Point || Line || Shape)
        implements HasLabel;

    private String HasLabel.label;

    public String HasLabel.getLabel() {
        return label;
    }
}
```

This is an **illustrative AspectJ fragment**, assuming the target types exist; it is not a complete application runnable with `javac`.

Meaning: modularize a role into **one shared extension**, instead of repeating field and method declarations for each type.

### 13.1. Do not confuse with pure Java interface fields

In pure Java, fields declared in an interface follow fixed language rules (`public static final`). AspectJ's inter-type member model can allow declaring an **instance field associated with an interface role** as part of its structural weaving capabilities.

This is an **AOP-language-specific feature**, not proof that pure Java source interfaces can contain mutable instance fields.

### 13.2. Avoid overly broad target patterns

A type pattern selecting hundreds of classes can:

- Attach roles to types that are not genuinely suitable.
- Create method/field conflicts in subclasses.
- Cause a library upgrade to break weaving.
- Impact serialization or reflection broadly.
- Alter exposed APIs without notifying the class-owning team.

Prefer small target type patterns, reviewed and tested for compile/weave regressions.

## 14. ITD and the Java inheritance model

Java has fundamental constraints:

- A class has only **one direct superclass** in the Java class inheritance system.
- A class can implement multiple valid interfaces.
- A `final class` cannot be directly subclassed by ordinary Java mechanisms.
- Sealed classes/interfaces restrict permitted subtypes.
- Records are classes with specific structural constraints, implicitly final and disallowing ordinary added instance fields.
- Certain types/binaries have special restrictions per VM, module, compiler, or Java language version.

ITD is not a "privilege to bypass all Java rules." A proper engine must respect type safety and VM rules, or explicitly document supported transformation limits.

### 14.1. Sealed types and `permits`

If a sealed interface permits only certain implementations, introducing it as a parent for a class outside the permitted set may be invalid. You must check the **post-weave hierarchy state** and compatibility with the Java version's semantics.

Do not assume ITD can automatically add a type into a sealed hierarchy without compiler and module coherence.

### 14.2. Records and immutable values

A Java record has component fields and specific construction, equality, and serialization rules. Adding arbitrary mutable instance fields via ITD may violate class-file/language limits or be unsupported by tools. When external metadata must be held for records, an **external association map**, event log, or wrapper may be more appropriate, though with its own ownership/GC semantics.

### 14.3. Enum, native, and JDK types

Special types or system-loaded classes may fall outside weaving scope. Do not infer that any binary can be transformed merely because bytecode sits on disk. Bootstrap classloaders, package/module integrity, and JVM constraints can prevent or limit manipulation.

## 15. Accessibility and module ownership

A public introduced method can change the API seen by consumers. However, distinguish:

- Visibility per the ITD language.
- Java visibility/access flags after weaving.
- Package containing the aspect and package containing the target.
- Module `exports`/`opens`, access via reflection.
- Classloader defining the type.
- Access permissions to the target's private/protected fields/methods.

In AspectJ, a **privileged** aspect has the ability to access non-public members of other types via the tool's mechanism. This is an option with high maintenance and privilege risks, not a requirement for every ITD.

### 15.1. Avoid requiring `privileged` when public APIs suffice

If an introduced method only needs to call public `target.id()`, do not depend on internal private fields of the target unnecessarily. Library upgrades can alter field layout while keeping public APIs; depending on private details makes weaving brittle.

### 15.2. Do not assume JPMS always permits it

In the Java Platform Module System, `exports` and `opens` control accessibility/reflective access by module. Weaving or class definition may carry specific requirements. Test against **a production-like module graph, classloader, and packaging**.

An example running on a simple classpath may not suffice to prove it works in a named module, plugin loader, or signed-JAR environment.

## 16. Signature collisions and member conflicts

Common situations:

1. The target already has a method with the exact name/parameter types the aspect wants to introduce.
2. Two aspects introduce a visible public method/field onto the same type.
3. A superclass or interface already has a method causing the introduced method to create ambiguous inheritance.
4. The new method affects overload resolution or generic type erasure.
5. A public field with the same name creates ambiguity when code accesses it.
6. The target changes in a new version, accidentally adding a method/field matching the old ITD.

### 16.1. Do not treat compile conflicts as minor errors to ignore

In Java, a call site can be resolved by overload resolution at compile time. Adding an overload can make old source code **fail to compile** or select a different method upon recompilation, even if old binaries still run.

Thus, public introduced members are a **real API change** requiring compatibility management.

### 16.2. Interactions between multiple ITDs

Per the AspectJ specification, certain conflicts between inter-type members can be resolved according to inheritance rules or precedence of declaring aspects. However, do not rely on vague precedence to legitimize two declarations with conflicting intents.

You should:

- Assign one owner per capability.
- Evaluate order/precedence when genuinely meaningful.
- Check build errors/warnings.
- Test full compile/weave with all aspects enabled.
- Have tests for expected overload selection and dispatch.

**Advice precedence** and **ITD conflict resolution** are related semantic areas, yet cannot be understood solely through "aspect A runs before aspect B."

## 17. Constructors, initialization, and invariants

An introduced field has a default value, yet a target method can observe the object inside a constructor while state is incomplete. ITD places extra logic into the initialization chain, so check:

- Field initializer ordering.
- Whether the superclass constructor calls an overridable method.
- Whether the target publishes `this` before initialization completes.
- At what stage the introduced method is called.
- Whether the introduced field is thread-safe if the object is shared.
- Whether idempotent setup or teardown is needed.

An example invariant:

```text
auditCount >= 0
owner != null before public business operation
```

If an introduced field is updated concurrently with `++` across multiple threads, it is **not automatically thread-safe**. Java type checking does not prove atomicity of the update.

### 17.1. Counting with `int++` is unsuitable for strict concurrency

`auditMarks++` in a single-threaded example is intentionally simple. For concurrent counters, look at atomic operations/synchronization or choose a thread-confinement model.

Do not assume an inter-type instance field having "per-object state" implies "state is always consistent across all threads."

## 18. Preserving APIs during structural extension

From a consumer's perspective, an ITD change can be seen as:

- Adding a method to a concrete type.
- Adding an implemented interface.
- Adding a public constructor.
- Adding a field observable via reflection.
- Changing a superclass or inherited methods.

Those changes can affect:

- Source compatibility when recompiling.
- Binary compatibility if woven artifacts and consumer compilation are out of sync in structure.
- Reflection and libraries relying on runtime class metadata.
- Serialization/deserialization.
- Dependency injection/lookup by interface.
- Logging/JSON mapping based on getters.
- Method handles, class-keyed caches, or constructor discovery.

### 18.1. "Adding a method" can be a breaking change

Although Java generally allows adding methods, in systems with many overloads, interface inheritance, or reflective mappers, a newly introduced method can alter call resolution/serialization. Evaluate with the compiler and integration tests, not merely by reading the raw source diff.

### 18.2. Woven version exists while consumer uses unwoven version

Two modules can reference the same name `Order` yet differ in artifact:

```text
Module A compiled against woven Order
Module B loads original unwoven Order
```

There is risk of linkage/typing/runtime errors or missing methods depending on context. Ensure **artifact/loader version consistency** and test the final packaging, especially with incremental builds, multi-module projects, shaded JARs, or plugin architectures.

## 19. ITD at compile time, weaving time, and class-loading time

Deployment models can vary:

### 19.1. Compile-time weaving

The compiler sees target source, aspect, and ITD declarations; it can put the declared structure into the final binary.

Advantages:

- Easy to report type conflicts during build.
- Consumer source can type-check against the combined model when built properly.
- Artifacts can be inspected before deployment.

Risks:

- Build configuration must supply sufficient sources and the right compiler.
- Multi-module setups must specify dependencies and compile/weave order.
- Unintegrated IDEs may misunderstand introduced methods.

### 19.2. Binary weaving / post-compile weaving

Previously compiled class files can be further transformed by a weaver.

Verify:

- Are we permitted to modify that artifact?
- Is the class file version supported?
- Which API do consumers compile against?
- Are digital signatures/JAR integrity affected?
- Do metadata, debug symbols, or other instrumentation tools conflict?

### 19.3. Load-time weaving

Classes are processed at load time per weaver/loader configuration.

Issues:

- Are classes loaded earlier transformed in time?
- Which version does parent-first/child-first loader pick?
- Are module access and bytecode verification valid?
- Are other instrumentations racing to transform the class?
- If consumers compiled with ITD yet runtime does not weave the class, are there linkage errors?

**Do not assume every structural transformation can be applied via retransformation after a class is loaded.** Java instrumentation/redefinition APIs have specific limits on schema changes (methods/fields/hierarchy); the tool must operate within VM-supported boundaries.

## 20. Comparison with mixin, decorator, composition, and extension methods

| Technique | Does the method appear on the real target class? | Changes `instanceof` of target? | What to watch |
| --- | --- | --- | --- |
| Successfully woven ITD | Possible | Possible when introducing interface | Compiler/weaver and compatibility |
| Java interface default method | Only when type implements interface per Java type rules | Only when type implements interface | Does not auto-add interface to old type |
| Manually written Java subclass | On subclass; original superclass unchanged | Subclass instances have valid subtypes | Constructors/final/hierarchy |
| Adapter/decorator | On adapter/decorator | Original target unchanged | Reference and identity differ |
| JDK dynamic proxy | On proxy implementing interface | Original target unchanged | Calls must go through proxy |
| Mixin library/runtime | Tool-dependent | Tool-dependent | Not by default bytecode ITD |
| Static utility method | No | No | Caller calls via utility/facade |
| Bytecode advice weaving | Does not auto-add members just because advice runs | Does not auto-change interface | Dynamic vs structural crosscutting |

**Do not call every form of "adding behavior" an ITD.** If data is held in a `WeakHashMap<Object,State>` outside the target, that is an **external association**, not necessarily an introduced instance field.

### 20.1. When an adapter is better than ITD

- The application does not own the vendor JAR.
- Cannot control the full compile/weave pipeline.
- Does not want to alter public type structure.
- Only needs to add a role at an API boundary it owns.
- Wants easy feature removal during library upgrades.
- Wants to support classes with restricted hierarchies.

### 20.2. When ITD has distinct value

- Consumers genuinely need the introduced **static type relationship**.
- Many target types share the same role and editing their sources is impractical.
- Per-instance state needs direct association with the target within tool-permitted scope.
- Build/test/packaging can control and verify weaving across relevant modules.

## 21. ITD and aspect lifetime are two different things

An aspect can have a singleton, per-object, per-control-flow, or other lifecycle depending on the engine. However, an introduced instance field means **state on the target**, not by default a field on the aspect instance.

Example:

```text
One aspect instance
  |
  +-- Order A has introduced auditMarks=1
  +-- Order B has introduced auditMarks=3
```

Do not infer that a singleton aspect makes all `Order`s share one counter. Conversely, if the aspect itself holds a `static counter` or mutable field on the aspect itself, it may be **shared** according to that lifecycle.

Testing must separate:

- State per individual target.
- State per aspect instance.
- Static/shared state.
- Per-thread/per-invocation state.
- State stored in an external registry.

Different state models yield different concurrency and serialization results.

## 22. ITD and calling methods from compiled code

An introduced method can be called:

- From source compiled with an ITD-supporting toolchain.
- Through an introduced interface after weaving.
- Via reflection after the class is loaded with the member.
- From previously compiled code against a suitable API when runtime preserves the right class contract.

Source compiled entirely with plain `javac` **prior to** ITD is unlikely to know the new member in its symbol table.

A typical scenario:

```text
Compile consumer against original Order:
    order.auditCount()  // plain Java compiler does not see method

Compile/weave consumer and Order under ITD-aware toolchain:
    method can become a valid symbol
```

**Source visibility and runtime classfile visibility are two distinct phases**; you must specify which compiler and which artifact consumers use. Do not just say "the woven class has the method so all Java source in every module will automatically compile."

## 23. Conflicts with private methods and encapsulation

ITD must respect access models. AspectJ also provides a `privileged aspect` mechanism, yet that is a high-privilege capability that can create coupling to target internals.

Design boundaries:

- Do not access vendor private fields just to save a getter unless strictly necessary.
- Do not introduce public methods that expose sensitive state.
- Do not create methods with the same signature yet a different contract from the target API.
- Do not alter invariants unknown to the target-owning team.
- Do not create a role that escalates operational privileges beyond the security model.
- Do not assume ITD `private` has the same scope as Java `private` inside the target.

This is not merely a syntax problem: ITD can alter the **API surface of a class** and therefore its trust boundary.

## 24. Serialization and persistence

An introduced field can cause additional state to exist on an object. However, from that you cannot automatically conclude:

- Java serialization will save fields compatibly with old versions.
- Adding the `Serializable` interface suffices for the object to be valid for serialization.
- Object restoration bypassing constructors always initializes introduced fields as intended.
- ORMs or JSON mappers will inspect fields/methods as you expect.
- Persistence schemas update automatically.
- Old/new versions of woven binaries exchange data safely.

You must specify:

1. Does the introduced state need persistence?
2. If not, can it be treated as transient/derived?
3. How will migrations work when versions add/remove members?
4. How are invariants maintained during deserialization?
5. Do `equals`/`hashCode`/`toString` contracts depend on the new state?
6. Will fields be exposed via reflection/introspection unintentionally?

**ITD changes structure; it does not manage migration.**

## 25. Multiple aspects extending the same type

A codebase might have:

```text
TraceFeature -> Order.traceId
AuditFeature -> Order.auditMarks
CacheFeature -> Order.cacheStatus
```

If each feature is independent with clear names/contracts, modularity can improve. However, if:

- Two aspects introduce the same public method.
- A method of feature A relies on a private field of feature B.
- Parent interfaces produce conflicting inherited methods.
- An update adds a new method to the target that collides with an old ITD.
- One feature is disabled while consumers still compile against the introduced API.

then the system can fail compilation/weaving or run incompatibly.

### 25.1. Designing ownership responsibility

Documentation should record:

- Aspect owner.
- Specific target type pattern.
- Introduced member signature and visibility.
- Method/field contract and initialization.
- Dependent features/aspects.
- Compatibility when disabling features.
- Build/weave conditions requiring simultaneous activation.

Do not stake entire correctness on **accidental aspect ordering**.

### 25.2. Changing APIs via a feature toggle

Disabling a before advice might only alter runtime behavior, whereas disabling an ITD can cause **members or interfaces to vanish from the class**. This is a larger type-schema change.

Therefore, ITD is unsuitable for per-request fluctuating feature flags if consumers depend on static introduced types. Treat it as part of a consistent artifact/deployment configuration.

## 26. Testing ITD at three layers

### 26.1. Compile/weave tests

Test that:

- Aspect and target compile/weave successfully.
- The interface role is introduced.
- Methods/fields/constructors are generated with expected signatures.
- No inheritance/erasure/visibility conflicts exist.
- The tool reports proper errors for intentionally invalid declarations.
- The actual build uses the right compiler/weaver version.

### 26.2. Runtime behavior tests

Test:

- `instanceof`/casts to the introduced role.
- Introduced methods execute properly and preserve invariants.
- Two target instances have independent introduced state.
- Exception propagation and side effects match contracts.
- Appropriate concurrency; no lost updates on shared objects.
- The final classloader genuinely loads the **woven binary**.
- Reflection sees only intended members.
- New constructors initialize state properly if used.

### 26.3. Regression/integration tests

Test:

- Starting the application/module in a production-like setup.
- Consumers compiling against exposed APIs.
- Consistent class/module versions between producer and consumer.
- Backward compatibility of old serialized data if required.
- No conflicts with other aspects.
- No unintended behavioral shifts in overloads/`equals`/`hashCode`.
- Disabling/removing ITD causes clear failure rather than silent late bugs.
- Vendor library upgrades do not cause type patterns to match unintended objects.

## 27. Recommended testing matrix

| Case | What to prove |
| --- | --- |
| Before weaving applied | Original target source has no new members |
| Successfully woven | Right types support new members/interfaces |
| Cast to introduced interface | Succeeds within right scope |
| Cast on unselected type | Does not automatically assume role |
| Call introduced method | Result/side effects are correct |
| Two instances | Introduced fields do not mix state |
| Introduced constructor | Initialization chain/invariants are proper |
| Existing method conflict | Compiler/weaver errors or handles per specification |
| Generic erasure clash | No unintended duplicate signatures produced |
| Existing superclass/interface | Does not violate type hierarchy rules |
| Final/sealed/record | Constraints properly checked by tool |
| Module/classloader | Artifact loads properly at runtime |
| Consumer compiled by another compiler | Do not assume ITD symbol visibility without right metadata |
| Serialization | Versioning and state persistence per contract |
| Concurrent updates | No lost state due to races |
| Multi-aspect ITDs | No public member/precedence conflicts |
| Removing an ITD | Consumers receive clear breaking-change notification |
| Clean vs incremental build | Same final class structure |
| Binary weaving on external libraries | Permitted and integrity-checked |
| Reflection mapping | No unintended properties exposed/added |

### 27.1. Checking boundaries with negative tests

A test suite that only proves ITD works on the easiest class is insufficient. Include cases that **must not be introduced** onto out-of-scope types, must not ignore conflicts, and must fail clearly if the loader does not load the woven binary.

### 27.2. Source vs binary verification

Some tools may display introduced structures differently in decompilers/reflection while semantics remain guaranteed by the tool. When bytecode-level verification is needed, inspect the packaged class artifact and run it for real. Do not rely on unwoven Java source as final proof.

## 28. When should ITD not be used?

Do not default to using ITD if:

- You only need to log before/after methods: **advice** may be better suited.
- You only need to attach behavior at an API boundary you own: **adapter/decorator** may be simpler.
- You lack control over compiler/weaver or deployment artifacts.
- The target is a class that cannot be safely restructured under Java type rules.
- A vendor SDK changes frequently without a stable binary contract.
- Per-request toggling is needed while compiled clients depend on the introduced interface.
- Serialization, ORM mapping, or module access risks outweigh the benefit.
- ITD merely masks a responsibility/ownership design issue that needs refactoring.
- The solution must be easily understood by teams using only standard Java compilers and reflection.

**Less invasive solutions generally deserve priority**, unless an added role and type structure are genuinely required.

## 29. Common misconceptions

**"AOP only has before/after/around."** Not in every model. Some AOP languages also support structural crosscutting, including ITD.

**"An around advice can make a target implement a new interface."** Not automatically. Advice does not equal changing a type schema.

**"A JDK proxy implementing `Auditable` means the original `Order` also implements `Auditable`."** False. Proxy and target are different objects/types.

**"ITD is directly editing source code."** Not necessarily. Tools can weave classes from source/binary without altering source files.

**"ITD works with every AOP engine."** False. Language/compiler/weaver support is required.

**"An introduced field is a singleton field of the aspect."** Not when declared as an instance field on the target.

**"`private` in an inter-type member means exactly a private field written in target source."** You cannot infer that; in AspectJ it is private to the declaring aspect.

**"An introduced constructor can arbitrarily assign `final` fields of the target."** Not under limitations published by AspectJ.

**"Writing no constructor in source means there is no constructor to collide with."** False. Java has implicit constructor rules.

**"`declare parents extends` ignores all Java inheritance rules."** No. The type hierarchy must still be valid.

**"Introducing an interface is a way to bypass sealed `permits`."** Do not assume; type/JVM rules and tool support must be satisfied.

**"ITD only changes behavior, not compatibility."** False. New public methods/interfaces/constructors are structural API changes.

**"Using the AOP compiler once makes every module automatically see ITD."** No. Consumers, classloaders, and runtime artifacts must be consistent.

**"Adding a field is safe for serialization/ORM."** No. It can alter layout, reflection, schema, and migration.

**"Having a new role means every running instance is immediately transformed."** Never assume that, especially with already-loaded classes and redefinition limits.

**"Every introduced member can be verified just by testing return values."** No. Type, reflection, binary, initialization, and integration tests are needed.

## 30. Practice exercises

### Exercise 1 — Advice or ITD?

Requirement: before each call to `Order.submit()`, record the start time. Is ITD necessarily required?

**Answer:** No. If only observing execution time, before/around advice is usually more direct. Only consider ITD if meaningful new structure/state is needed on the type.

### Exercise 2 — Role for a legacy class

`Order` does not implement `Auditable`; consumers want to receive the `Order` instance itself under the `Auditable` interface in the woven artifact. Which mechanism fits?

**Answer:** ITD `declare parents ... implements` along with method implementations can fit if the engine supports it and the class/weaving is valid. An adapter only makes a wrapper implement the interface without changing the `Order` type.

### Exercise 3 — State across multiple instances

Introduced field `private int Order.marks`; two `Order`s are created and `mark()` is called twice on the first object. Does the second object automatically have a count of 2?

**Answer:** No; an introduced **instance field** attaches per object under target-state semantics. Updates to the first object do not automatically update the second object.

### Exercise 4 — Method conflict

After deploying ITD `Order.auditCount()`, the `Order` author adds a method with the same signature in the next version. What must be done?

**Answer:** Check compiler/weaver conflicts, decide ownership/new structure, and update the contract; do not arbitrarily assume both methods coexist or one always wins.

### Exercise 5 — Final class

`FinalOrder` is final but has a public API allowing an adapter. Must it be subclassed to add a role?

**Answer:** A final class cannot be subclassed in standard Java. An adapter is a clean separate choice; how far ITD applies depends on the kind of introduction and tool limits—do not guess that `final` can be ignored.

### Exercise 6 — Implicit constructor

The target source declares no constructor. An ITD wants to introduce a no-arg constructor. Is it guaranteed not to conflict?

**Answer:** No. Java generates an implicit default constructor under matching conditions; check signatures and AOP compiler rules.

### Exercise 7 — Pure Java 17

Why is the command `javac Order.java AuditIntroduction.aj` invalid in the ITD example?

**Answer:** `.aj` contains AspectJ syntax, not pure Java source. A supporting compiler/weaver and proper build configuration are required.

### Exercise 8 — Unwoven runtime

A consumer compiles successfully against an introduced method, yet the runtime loads the original `Order.class`. What could happen?

**Answer:** Runtime type/members are missing relative to the compile-time contract; linkage or cast/method resolution errors can happen depending on the call path. Verify the right artifact and loader.

### Exercise 9 — Security

An introduced public method returns the contents of a target's private token. Is "just adding a method" harmless?

**Answer:** No. It expands the API and can expose data. Evaluate security/ownership/trust boundaries.

### Exercise 10 — Concurrent counter

An introduced field `int marks` is incremented via `marks++` on the same `Order` from multiple threads. Is the final number guaranteed to equal the total call count?

**Answer:** No. `++` does not guarantee atomic updates across multiple threads; appropriate synchronization/atomics must be used if the contract requires an exact count.

## 31. Evaluation checklist before applying ITD

- [ ] The goal genuinely requires **changing type structure**, not just intercepting method invocations.
- [ ] The tool in use supports the exact kind of ITD required.
- [ ] Tool-specific syntax is clearly distinguished from pure Java 17.
- [ ] Declaring aspect and target types are known, with narrow type patterns.
- [ ] Fields/methods/constructors/parents to introduce are clearly specified.
- [ ] Type/signature, erasure, overload, and inheritance conflicts are checked.
- [ ] Visibility of inter-type members is checked per tool semantics.
- [ ] No private state is leaked through introduced public APIs.
- [ ] Initializer order, constructor chains, and invariants are evaluated.
- [ ] No misplaced confidence that an ITD constructor can assign target `final` fields.
- [ ] Final/sealed/record/enum and hierarchy constraints are checked.
- [ ] Source/binary/load-time weaving support is verified.
- [ ] Consumer modules compile against the introduced type model.
- [ ] Runtime loads the right woven binary; loader/module configuration matches.
- [ ] No assumption that structural redefinition applies to already-loaded classes.
- [ ] Ownership/compatibility plan exists for library upgrades.
- [ ] Policy exists for multiple aspects introducing members.
- [ ] Reflection, serialization/ORM schema limits, and persistence migrations are reviewed.
- [ ] Thread safety of introduced mutable state is verified.
- [ ] Positive/negative compile-time and runtime tests exist.
- [ ] Tested with deployment/packaging/profiles close to production.
- [ ] Contract and breaking changes documented when adding/removing roles.
- [ ] Rollback/alternative adapter plan exists if weaving fails.
- [ ] Proxies/decorators are not mistaken for real ITD.
- [ ] Official documentation for the exact compiler version in use has been consulted.

## 32. Reference materials

The following sources describe **the semantics of AspectJ, an AOP tool with ITD**. They do not make ITD a universal feature of every AOP mechanism:

- [Eclipse AspectJ – Inter-type declarations](https://eclipse.dev/aspectj/doc/released/progguide/language-interType.html): member kinds, `this`, visibility, and role introduction.
- [Eclipse AspectJ – Static crosscutting](https://eclipse.dev/aspectj/doc/released/progguide/semantics-declare.html): grammar and rules for method/field/constructor/parent declarations, conflicts, initialization, access modifiers.
- [Eclipse AspectJ – Quick reference](https://eclipse.dev/aspectj/doc/latest/progguide/quickreference.html): ITD and `declare parents` syntax.
- [Eclipse AspectJ – Roles and views](https://eclipse.dev/aspectj/doc/released/progguide/examples-basic.html): role introduction examples over existing classes.
- [Java SE 17 – Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): for contrasting dynamic proxies that **do not alter the target's type**.
- [Java Language Specification 17](https://docs.oracle.com/javase/specs/jls/se17/html/index.html): rules for types, inheritance, constructors, `final`, and sealed types.

To use a specific compiler/version, check its release notes, corresponding Java bytecode support, and test compiling/weaving on the actual classpath/module path.

## 33. Conclusion

**An inter-type declaration is a way to modularize a change to a type's structure, not merely inserting instructions before/after a call.** When supported by the compiler/weaver, an aspect can introduce fields, methods, constructors, and `implements`/`extends` relationships per language rules, enabling existing types to gain clear roles or capabilities.

The greatest value is **intentional structural crosscutting**. Yet along with it comes greater responsibility for **type safety, constructors/invariants, hierarchy, visibility, source/binary compatibility, serialization, and deployment**.

Verify three things before applying: **is extending the type genuinely needed or are advice/adapters sufficient; does the AOP tool support ITD with the exact intended semantics; and is the entire consumer–compiler–woven artifact–runtime chain consistent**. A good ITD should be both convenient to modularize and verifiable, rather than injecting new structure into the system without a contract or a safe upgrade path.