# Ability to Intercept External Libraries and Code Ownership Limits Across AOP Weaving Times

## 1. Problem Statement: Can AOP Intercept Code We Did Not Write?

In **Aspect-Oriented Programming (AOP)**, an **aspect** contains logic for a cross-cutting concern (logging, timing, auditing, error monitoring, policy checks, etc.). A **pointcut** selects **join points** within the tool's interception model; **advice** is combined into the corresponding execution path through **weaving** or interception.

A practical question immediately arises when an application calls a third-party library:

> We do not have the source code and cannot edit the library's classes. Can we still add logging, tracing, or condition checks to calls involving that library using AOP?

**The answer is: yes in many cases, though not always.** Capability depends simultaneously on:

1. **The kind of join point to observe**: the call site in our code, or the method body inside the library?
2. **Weaving timing**: compile time, class-load time, or along runtime call paths.
3. **Code scope that can be processed**: only application code, or including already-compiled library binaries.
4. **Access permissions and technical compatibility**: class loaders, modules, transformation permissions, bytecode, native code, agent config.
5. **Ownership and usage rights**: are we allowed to modify/redistribute the artifact, or only use it via its API?
6. **Impact on library contracts**: return values, exceptions, thread safety, performance, version upgrades, and safety.

The goal of this lesson is to build a **well-grounded** way to evaluate when an aspect must touch external library behavior, without assuming "having a pointcut intercepts every class."

This lesson presents **general AOP from basic to advanced**; Java 17 examples illustrate specific limits and tools at the JVM layer, without treating one concrete implementation as the universal definition of AOP.

## 2. "Code Ownership" Has Multiple Meanings

When saying "we do not own the library source code," distinguish these layers:

| Layer | What We May Have | What We Do Not Necessarily Have |
| --- | --- | --- |
| **Source code** | Only compiled JAR/`.class` | Right to edit source or view internal implementation |
| **Artifact** | Right to download, run, cache | Right to modify original files and distribute modified builds |
| **Runtime environment** | Right to configure our own app/JVM | Right to instrument processes managed by third parties |
| **Call path** | Can change where our app creates objects and calls APIs | No control over internal calls inside the library |
| **Class loader/module** | Can configure some loading setup | Cannot open every module or loader boundary |
| **API contract** | Uses public APIs/documented extensions | Must not depend on unstable private internals |
| **License & policy** | Usage rights under license | No automatic right to transform, repackage, or redistribute |

**Lacking source does not mean lacking interception ability**, because many techniques operate on bytecode or call sites. However, **being technically able to modify bytecode does not mean having legal or policy permission to do so**.

If a library contains code managed by another organization, check licensing agreements, distribution terms, security controls, and support obligations. This lesson is not a substitute for legal advice; the goal is identifying risks that must be evaluated.

## 3. Three Questions Before Choosing a Technique

Before deciding to "weave" an external library, separate three goals:

**A. Want to observe calls from our code to the library?**

```text
Application -> library.execute()
       ^
       |
Call site in application code
```

We can observe at the **application boundary**, such as via a wrapper/proxy or weaving at application call sites, **without needing** to alter `library.execute()`'s body.

**B. Want to intercept every execution of methods inside the library?**

```text
Application ---> Library.publicMethod()
                     |
                     +-- Library.privateHelper()
                     +-- Library.internalCall()
```

If advice must run even when the library calls its own methods, many mechanisms intercepting only via an application-side proxy will **not suffice**. Weaving/instrumentation on library classes may be needed, if technically and legally permitted.

**C. Want to observe work outside the JVM or outside the process?**

```text
Application JVM -> HTTP/IPC -> Remote Vendor Service
```

Weaving Java classes in the application **does not automatically intervene** in code running on a third-party server. We can observe requests/responses only at our client boundary unless authorized to deploy tooling on the target system.

These three goals differ in control scope, evidence, and technique.

## 4. Does the Join Point Sit on the Caller Side or Callee Side?

This is foundational to the lesson.

A **method-call join point** describes a location invoking a method. If the invocation site lies in application code we build, a weaver supporting call join points can intervene right there even when **the target is an external library**.

A **method-execution join point** describes the boundary of executing the method body. If that body belongs to a library class, injecting advice into that execution may require having the library class bytecode within weaving scope.

```text
Our Application                     Third-Party JAR
+------------------------+          +------------------------+
| Checkout.placeOrder()  |          | Gateway.send()         |
|                        |          |                        |
|  gateway.send(data) ---+--------->| executes send(data)    |
|          ^             |          |       ^                |
|       call site        |          |    execution           |
+------------------------+          +------------------------+
```

In tools supporting both kinds, a pointcut selecting **call** can operate on the left, while selecting **execution** requires evaluating transformation scope on the right.

Do not infer that every AOP language/tool offers both call and execution join points. Some tools only support calls passing through interfaces/proxies or a specific subset of methods.

### 4.1. Internal Calls Are Easy to Miss

If the library invokes `this.internalMethod()` on the same object, a proxy placed **outside** the library may only see the entry call from the application, missing individual internal calls.

Conversely, weaving directly at execution of the internal method can observe it if that point kind is supported and the corresponding class was processed.

Therefore, decide whether **coverage aims at the entry boundary or all internal executions** before writing pointcuts.

## 5. Comparison Across Weaving Times

| Timing/Interception Approach | Needs Library Source? | Needs Modifying Library Bytecode? | Typical Capabilities and Limits |
| --- | --- | --- | --- |
| **Compile-time weaving from source** | Usually needs source or suitable input representation | Can emit woven artifact | Limited without rights to rebuild the library |
| **Binary/post-compile weaving** | Not necessarily | Yes, if weaving library artifact directly | Must check licenses, digital signatures, bytecode compatibility, distribution |
| **Load-time weaving** | Not necessarily | Transforms bytes on load; may leave JAR on disk intact | Depends on agent/class loader/modules, timing, and class scope |
| **Runtime proxy/interception** | No | Usually no | Intercepts only calls through proxy/interceptor; misses internal calls automatically |
| **Runtime class retransformation** | Not necessarily | Replaces definition in VM when supported | Constrained in capabilities, class types, and structural changes |
| **Library-provided API hooks/callbacks** | No | No | More stable if API is designed for extension, but limited to hook scope |
| **Observing at network/IPC boundary** | No | No | Sees client interaction, misses remote service internals |

This is a table of **general capabilities**, not a guarantee that one specific tool handles every cell. A compile-time solution may accept bytecode inputs; a runtime tool may generate subclass proxies; check actual capabilities in tool docs and tests.

### 5.1. From "Cannot Edit Source" to "Cannot Edit Artifact"

Having source differs from having the right to redistribute a modified JAR. An organization may permit running an agent/instrumentation in its own test environment while forbidding republishing a library in modified form. Never equate "no source needed" with "no copyright/licensing constraints."

## 6. Compile-Time Weaving When the Library Is Not Built by Us

If building only **application code**, the compiler can see application call sites yet does not necessarily have permission to alter method bodies inside a vendor JAR.

Three situations exist:

1. **Weaving only application code:** logic can be injected at join points in our own code, such as calls to vendor APIs if supported by the model.
2. **Feeding library bytecode into a binary weaving step:** library classes can be modified without source if tool and usage rights allow.
3. **Library pre-woven by the vendor:** we receive an already-woven artifact; check clearly which advice already exists and whether it conflicts with other instrumentation.

Consequences to verify:

- The transformed library may fail to match checksums/digital signatures of the original release.
- Ensure classpath/modulepath holds the **woven version** without mixing in the original.
- Maintain version documentation and reproducible build procedures.
- When the vendor updates the JAR, re-weaving and re-testing may be required.
- A transformation altering ABI or behavior may void vendor support.

### 6.1. Signed JAR Risks

A digitally signed JAR can contain content-verification metadata. Modifying signed entries without proper re-signing workflows can cause signature verification failures or violate distribution policies. Never assume "it re-zipped/re-JARed fine" means the artifact remains valid.

If direct transformation is needed, manage provenance: original build, hash, transform step, transformed build, proper signing/approval, and authorization to perform it.

### 6.2. Not Just a Pointcut Syntax Issue

A syntactically valid pointcut still has no effect if **library classes are not in the weaving input set**. Conversely, overly broad weaving may touch vendor classes unintentionally, raising performance and compatibility risks.

## 7. Load-Time Weaving: Intervening at Class Load Time

On the JVM, instrumentation mechanisms can register transformers and receive class bytecode before a class is defined. This is one route to applying behavior to library bytecode **without modifying the JAR on disk**.

Conceptual pipeline:

```text
Vendor library JAR (original bytes)
             |
             v
        Class loader
             |
             v
    Class-file transformer
             |
     +-------+--------+
     |                |
Not selected     Selected class
     |                |
     v                v
 Keep bytes     Emit transformed bytes
     |                |
     +-------+--------+
             |
             v
     JVM define class
             |
             v
   Effective execution path
```

This is a conceptual model. Some tools rewrite bytecode structure at load time; others use dedicated dispatch/tracking mechanisms.

### 7.1. Capabilities of Java Instrumentation

Java 17 provides the `java.lang.instrument.Instrumentation` and `ClassFileTransformer` APIs. An agent can register a transformer to process class definitions; some environments support retransformation or redefinition of classes.

**Not every running class can be modified**, and not every class change is valid. The API exposes capability checks such as `isModifiableClass` and `isRetransformClassesSupported`; unsupported operations can throw corresponding errors.

Within retransformation limits, structural class changes such as adding/removing fields or methods may be forbidden even when method body edits are allowed under specific constraints. Do not infer "agent attached successfully" means every transformation is possible.

### 7.2. Load Timing Can Determine the Outcome

A class already loaded before the agent/transformer activates may not receive advice like a class loaded afterward. To affect already-loaded classes, verify **retransformation/redefinition support** and configure requesting that capability.

Never assert a system can always retroactively patch every class. Reality depends on the JVM, agent manifest, class kind, state, and bytecode change kind.

### 7.3. The Original JAR Is Not Necessarily Runtime Bytecode

With load-time weaving, running `javap` on the original library may show no advice instructions because transformation happens only when classes load. To inspect actual code, use transformer logs, bytecode dumps, or environment-supported diagnostic tools.

## 8. Runtime Proxy: Intervening When Controlling the Call Path

Proxies fit when the application **controls how library objects are obtained and invoked**, especially if the library exposes clean interfaces.

```text
App -> VendorInterface proxy -> interceptor -> VendorImplementation
```

**Advantages:**

- Leaves library source and class files untouched.
- Can wrap application calls for timing, logging, auditing, or error translation.
- Easy to separate observation logic from vendor objects and test with fakes.
- Generally lower risk than internal bytecode transformation.

**Limits:**

- Callers must actually use the **proxy**.
- Direct calls to the target bypassing the proxy are missed.
- Internal calls from the target to other methods on `this` usually bypass the proxy.
- An interface proxy implements chosen interfaces rather than subclassing the vendor class.
- Does not automatically intercept constructors, static methods, final methods, or field access.
- Some APIs are not interface-based or do not permit swapping instances as the application requires.

In Java, **JDK dynamic proxies create instances implementing declared interfaces**; they cannot be used as a universal solution to wrap classes without interfaces. Other tools can create subclass proxies, yet carry their own limits when classes/methods cannot be overridden, constructors are complex, or class structure forbids subclassing.

## 9. Complete Java 17 Example: Intercepting an External Library Without Modifying Vendor Code

We simulate a vendor library using **two separate files**, and an application using JDK dynamic proxies to intercept calls going through the interface. This example is **runnable with Java 17**, not a general AOP engine.

Observation goals:

- Calls through the proxy have before/after steps.
- Direct calls to the vendor have no advice.
- Internal calls on `this` inside the vendor are unseen by the proxy.
- Exceptions thrown by the vendor can be unwrapped from reflection wrappers by the handler and propagated to the caller.

### 9.1. "External Library" Code — `VendorGateway.java`

```java
public interface VendorGateway {
    String send(String id, int amount);
}
```

### 9.2. "External Library" Implementation — `VendorClient.java`

```java
public final class VendorClient implements VendorGateway {
    @Override
    public String send(String id, int amount) {
        System.out.println("vendor:send:" + id + ":" + amount);
        if (amount < 0) {
            throw new IllegalArgumentException("negative amount");
        }
        return "ACCEPTED:" + id;
    }

    public String internal(String id, int amount) {
        return send(id, amount);
    }
}
```

`VendorClient` is marked `final` here to illustrate that the application **does not need to subclass** when using an interface proxy. Calling `internal` is a direct call on the vendor object, and `send` inside it runs on that same object as well.

### 9.3. Application Code — `ThirdPartyInterceptionDemo.java`

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ThirdPartyInterceptionDemo {
    public static void main(String[] args) {
        VendorClient vendor = new VendorClient();

        VendorGateway intercepted = (VendorGateway) Proxy.newProxyInstance(
                VendorGateway.class.getClassLoader(),
                new Class<?>[] { VendorGateway.class },
                (proxy, method, arguments) -> {
                    String id = (String) arguments[0];
                    System.out.println("advice:before:" + id);
                    try {
                        Object result = method.invoke(vendor, arguments);
                        System.out.println("advice:after:" + id);
                        return result;
                    } catch (InvocationTargetException wrapper) {
                        Throwable original = wrapper.getCause();
                        System.out.println("advice:error:" + id + ":"
                                + original.getClass().getSimpleName());
                        throw original;
                    }
                }
        );

        System.out.println("caller:proxy:" + intercepted.send("A", 20));
        System.out.println("caller:direct:" + vendor.send("B", 30));
        System.out.println("caller:internal:" + vendor.internal("C", 40));

        try {
            intercepted.send("D", -1);
        } catch (IllegalArgumentException original) {
            System.out.println("caller:caught:" + original.getMessage());
        }
    }
}
```

### 9.4. Compiling and Running

Place all three files in one directory, using JDK 17 or higher:

```bash
javac VendorGateway.java VendorClient.java ThirdPartyInterceptionDemo.java
java ThirdPartyInterceptionDemo
```

Deterministic output:

```text
advice:before:A
vendor:send:A:20
advice:after:A
caller:proxy:ACCEPTED:A
vendor:send:B:30
caller:direct:ACCEPTED:B
vendor:send:C:40
caller:internal:ACCEPTED:C
advice:before:D
vendor:send:D:-1
advice:error:D:IllegalArgumentException
caller:caught:negative amount
```

### 9.5. Explaining the Call Paths

1. `intercepted.send("A",20)`: caller goes through the proxy, producing `advice:before` and `advice:after`.
2. `vendor.send("B",30)`: caller calls the target **directly**, bypassing the proxy, so no advice runs.
3. `vendor.internal("C",40)`: app calls the helper directly; inside the target `this.send(...)` runs without passing through the proxy, so no advice runs.
4. `intercepted.send("D",-1)`: before advice runs; vendor throws `IllegalArgumentException`; `Method.invoke` wraps it in `InvocationTargetException`; handler extracts the cause and rethrows the original error for the caller to catch.

**Limitation to understand:** in case (3), the application can explicitly create a wrapper for `internal` if it needs to observe **entry** calls from the app. However, that does not automatically intercept internal calls inside the library.

### 9.6. Why Is This Not Bytecode Weaving?

- Does not modify `VendorClient.class`.
- Does not compile a pointcut DSL.
- Does not intercept all VM-wide calls to `VendorClient.send`.
- Cannot see vendor constructors/fields/private methods.
- Only callers using `intercepted` are routed through the handler.

The example demonstrates **call-path control**, not proof that an AOP tool can intervene in external library bytecode.

## 10. Simulating a Library Packaged as a JAR

In real projects, vendor code is typically distributed as a JAR. The example above can be split along build boundaries:

```text
VendorGateway.java + VendorClient.java -> vendor.jar
ThirdPartyInterceptionDemo.java        -> app using vendor.jar
```

Illustrative commands on JDK 17, run from a directory containing both vendor files:

```bash
javac VendorGateway.java VendorClient.java
jar --create --file vendor.jar VendorGateway.class VendorClient.class
javac -cp vendor.jar ThirdPartyInterceptionDemo.java
```

Run on operating systems using a colon classpath separator:

```bash
java -cp ".:vendor.jar" ThirdPartyInterceptionDemo
```

On Windows, the classpath separator is typically a semicolon:

```text
java -cp ".;vendor.jar" ThirdPartyInterceptionDemo
```

In this simulation, vendor class files might remain in the working directory after building; that does not change that the proxy **did not alter** the vendor. To ensure a clean packaging test, run from a clean app directory containing only the JAR and app code. **Do not treat this example as instructions for repackaging commercial libraries without checking usage rights.**

## 11. When the Library Provides No Interface

Suppose there is only:

```java
public final class VendorUtility {
    public static String normalize(String value) {
        return value.trim();
    }
}
```

This is an illustrative code snippet, without `main`.

With JDK dynamic proxies, we **cannot directly turn `VendorUtility` into a proxy of the same class type** as in the interface example because JDK proxies implement interfaces.

Design-level alternatives:

1. **Application-owned adapter:** define your own interface and implement it with an adapter calling `VendorUtility.normalize`. Advice can observe calls through the adapter.
2. **Wrapper/facade:** route all application calls to the library through one central entrypoint.
3. **Official hooks/callbacks:** if the vendor provides supported extension APIs.
4. **Bytecode weaving/instrumentation:** only when technical capability and usage rights align.
5. **Boundary observation:** observe inputs/outputs where the application meets the library.

An adapter does not intercept calls where other code still invokes `VendorUtility` directly. To enforce consistent policies, application architecture must genuinely route critical call paths through the adapter.

### 11.1. Final Classes and Final Methods

Because `final` classes cannot be subclassed normally, subclass-based proxies face limits. Similarly, `final` methods cannot be overridden in subclasses.

However, **this is not a universal limitation of all bytecode instrumentation**: a class transformer with proper permissions and capabilities can use approaches independent of overriding. Do not conclude "final method means all AOP is powerless."

### 11.2. Constructors and Static Methods

JDK dynamic proxies do not turn constructors or static methods on vendor classes into regular interface calls through a proxy. If observing these points is needed, evaluate other join point models and weaving capabilities, or place an application-owned factory/adapter.

## 12. Non-Public Classes and Members: Access Boundaries

`private`, package-private, `protected` members, and internal implementations make interception harder than public APIs.

Distinct issues not to conflate:

- **Java access control:** does application code have permission to call the member directly?
- **Reflection access:** is deep access to the member allowed?
- **JPMS/module encapsulation:** is the package exported/opened to the relevant module?
- **Instrumentation permission/capability:** is the class modifiable and transformation valid?
- **Runtime calling model:** do actual calls traverse a managed interception path?

A bytecode transformation engine does not necessarily use reflection to invoke private methods; conversely, reflection throwing `InaccessibleObjectException` does not prove all other interception techniques are impossible.

**The right approach is verifying each boundary for the specific tool in use**, rather than inferring conclusions from the single keyword `private`.

### 12.1. Java Module System (JPMS)

A library may reside in a named module with explicit `exports` and `opens` rules. Exported packages allow public API access under module rules; opening packages serves deep reflection within defined scopes. The two concepts are not identical.

In environments enforcing module encapsulation, an AOP solution using deep reflection may need valid package-opening configuration or corresponding instrumentation mechanisms. Changing module policies impacts security and maintainability; do not casually open entire modules.

A Java agent can use certain module-related instrumentation APIs, yet having an agent does not "automatically bypass every barrier." Check permissions, module readability, access, and VM limits.

## 13. Class Loaders and Visibility Scope of External Libraries

A Java class is identified not solely by its fully qualified name; the **defining class loader** also matters for class identity inside the JVM.

Two versions of a class with the same name defined by two different loaders may not be equivalent at runtime. This affects:

- Which interfaces a loader sees to construct a proxy.
- Whether the loader can load advice/helper classes.
- Whether an agent sees and transforms all appropriate loaders.
- Whether a dynamically loaded plugin carries its own copy of a vendor library.
- Risks of `ClassCastException`, `LinkageError`, or version conflicts.

### 13.1. Libraries in Plugins or Containers

A plugin application may use a separate loader per plugin. If advice helpers reside only in the main application class loader, transformed bytecode inside a plugin may reference helper types invisible to the plugin, causing linkage errors.

This is why **being able to weave a class does not mean that class will execute successfully**: references injected by the weaver must also satisfy access and class-loading constraints.

### 13.2. Classes Loaded by the Bootstrap Loader

Some core Java classes are loaded by the bootstrap loader or special mechanisms. Instrumentation may have support and auxiliary configuration paths, yet one cannot assume all foundational classes may be transformed or that every helper class is visible from the bootstrap context.

For core classes, the blast radius across the entire JVM is especially high. Instrument only with clear goals, supported tooling, and rigorous compatibility testing.

## 14. Native/JNI Libraries and Code Outside the JVM

If a Java library calls native methods or transitions to C/C++ via JNI/FFI, Java AOP can intervene at the **Java boundary** but cannot automatically inject advice into individual native instructions.

```text
Java application
    |
    v
Java wrapper (interceptable)
    |
    v
JNI/native bridge
    |
    v
Native library (not automatically in Java join-point model)
```

Observing details inside native code requires tools suited to the runtime/native layer and corresponding deployment rights. Similarly, an HTTP call to an external vendor service provides client-side measurement points only when we do not control the server process.

Do not describe a Java pointcut as "intercepting every function of an external library" when a major portion lies outside the supported join point model.

## 15. Risk Governance When Transforming Third-Party-Owned Artifacts

Directly touching vendor bytecode carries higher risk than using public APIs via wrappers.

### 15.1. Licenses, Digital Signatures, and Provenance

Questions requiring answers:

1. Does the license permit **modifying the installation** in our own environment?
2. Is **redistributing** a transformed JAR allowed?
3. If the artifact is digitally signed, how does transformation affect verification?
4. Who is responsible for providing security patches and new versions?
5. Can hashes of the original and woven builds be traced?
6. Is there an approval workflow for changes in bytecode or agent configuration?

Do not turn every choice into a complex legal debate: **if a public-API wrapper fully meets requirements, do not transform a third-party artifact merely because you technically can**.

### 15.2. Vendor Support and Version Upgrades

A pointcut targeting a private method `processInternal` may work on one library release and break when the vendor refactors. Versioned public APIs are usually more stable than internal details.

On every vendor upgrade:

- Compare signatures and bytecode structures if instrumenting internals.
- Check whether previously woven shadows still exist.
- Test correctness, performance, and exceptions.
- Verify module/class loader permissions.
- Save a report of changed join point sets.
- Update configuration or remove unnecessary instrumentation.

## 16. Costs of Approaches: Beyond Runtime Overhead

| Approach | Runtime Cost | Build/Deploy Cost | Maintenance Cost |
| --- | --- | --- | --- |
| Wrapper/adapter | One extra call layer/helper logic | Typically low | Must migrate all necessary callers |
| Interface proxy | Dispatcher and advice per invocation | Setup to create/substitute instances | Managing bypasses and interface contracts |
| Compile/binary weaving | Can optimize well or have runtime guards | More complex build/artifacts | Re-weave on vendor upgrades |
| Load-time weaving | Transform cost on load + runtime advice | Agent/loader/module/config | Diagnosing unwoven classes |
| Retransformation | VM limits and conversion cost | Managing agent attach/lifecycle | Hard to guarantee all classes/states |
| Network boundary tracing | Depends on client/handler | Client/transport config | Cannot observe internals |

Real costs must be **measured**, not guessed from technical labels. A proxy on a hot spot can introduce significant overhead; a transformer injecting too much advice can also be expensive. Conversely, a simple wrapper can make interception boundaries explicit and easy to test.

### 16.1. Static Matches and Dynamic Guards

If a pointcut selects a library by method name yet also checks runtime parameter/object conditions, part of the logic can be decided upfront while the rest must be checked on each matching invocation.

Do not set `cached=true` by signature across all runs when outcomes depend on argument values. For instance, amounts of 20 and 20,000 on the same method must be distinguished if policy enforces a threshold.

## 17. Common Mistakes When Applying AOP to External Libraries

**Mistake 1 — "Without source, AOP can do nothing."** False. Call-site weaving, binary/load-time instrumentation, proxies, or wrappers can work without modifying vendor source.

**Mistake 2 — "Having a pointcut touches every method in the JAR."** False. Join point model, weaving scope, loaders, modules, and access permissions all matter.

**Mistake 3 — "A proxy wraps every internal call."** No. Interface proxies only see calls passing through the proxy object; target self-calls on `this` may bypass it.

**Mistake 4 — "A final class means no AOP mechanism can intervene."** No. `final` blocks subclassing/overriding, not all bytecode instrumentation techniques.

**Mistake 5 — "Once an agent is running, every loaded class has advice."** No. Check when the agent/transformer activated and retransformation support.

**Mistake 6 — "Modifying a signed JAR and repackaging is fine."** Not guaranteed. Signatures and distribution policies may become invalid.

**Mistake 7 — "Using reflection accesses every private method."** No. Access rules, JPMS, and runtime config can restrict it.

**Mistake 8 — "Wrapping Java calls means seeing all native activity."** No. Native code lies outside standard Java join point models.

**Mistake 9 — "Transforming vendor methods does not affect support/warranty."** Cannot assert this. Read terms and assess liability when incidents occur.

**Mistake 10 — "Seeing one log line from a call proves full coverage."** No. Verify direct calls, internal calls, static calls, async paths, and other library versions.

## 18. Testing Before Claiming Interception Succeeded

A test suite should cover **places where advice must run** and **places where it must not run**.

| Test Case | What to Verify |
| --- | --- |
| App call via proxy | Advice runs the right number of times |
| Direct call to target | Not mistakenly assumed to go through proxy |
| Internal call `this.method()` | Behavior matches tool limits |
| Overloaded methods | Neither over-matches nor misses signatures |
| Final/static/constructor | Supported or not per the specific technique |
| Private methods | Not assumed accessible by default |
| Class loaded before transformer | Is retransformation needed/permitted |
| Different class loaders | Can helpers/advice link properly |
| Named module | Export/open/readability permissions appropriate |
| Signed JAR | Artifact still valid under policy |
| Method throws exception | Caller sees error/cause per contract |
| Post-processing advice throws | Business failure not confused when side effects occurred |
| Multiple aspects match | Effective ordering is correct |
| Concurrent hot path | No context mixing, no excessive overhead |
| Vendor JAR upgrade | Report changes in matched points |
| Native or remote library | Java/client boundary understood accurately |

### 18.1. Three-Layer Evidence

To avoid missing gaps, collect:

1. **Structural layer:** which shadows the pointcut selects, which classes enter weaving.
2. **Deployment layer:** whether transformers/proxies/adapters are properly installed and wired.
3. **Runtime layer:** whether real invocations pass through advice, guards, and continuations per policy.

A static pointcut match report is insufficient if calls bypass proxies. A runtime log from one call path also fails to prove every method in the JAR was woven.

## 19. Diagnosing When Advice Fails to Run in a Vendor Library

Follow this sequence:

1. **Reproduce the exact call path:** does the client go through a proxy or call directly?
2. **Identify the desired point:** app call site, vendor execution, or native/remote boundary?
3. **Check pointcut syntax and signatures:** declaring type, overloads, modifiers, subtypes, and annotations.
4. **Verify weaving scope:** app-only, external JARs, specific packages/classes.
5. **Check class loaders/modules:** did the running class come from another loader, unopened module, or duplicate class?
6. **Check load timing:** was the class loaded before the transformer or excluded from retransformation?
7. **Check class modification rights/mechanics:** is the class modifiable, bytecode valid, and helper classpath complete?
8. **Check dynamic guards:** did parameters, runtime types, or context cause the pointcut to miss?
9. **Check other advice:** an outer around advice may block `proceed` from reaching inner pointcuts.
10. **Read weaver logs and reports:** do not confuse "no logs" with "no weaving."
11. **Reduce to minimal repro:** test one call via proxy and one bypass call.
12. **Verify build/versions:** right vendor JAR and right agent configuration?

**Do not fix errors by expanding wildcards indefinitely.** If the issue is class loaders or unproxied call paths, broader pointcuts won't solve it and will cause unintended interception.

## 20. Selection Matrix by Need and Control

A practical decision table:

| Goal | What Do You Control? | First Option to Consider | When Stronger Options Are Needed |
| --- | --- | --- | --- |
| Time all app calls to vendor API | Where app creates/calls client | Wrapper, interface proxy | Call-site weaving if many paths are hard to change |
| Observe vendor private helper | Only have the JAR | Check public APIs/hooks first | Bytecode weaving if truly needed and permitted |
| Intercept external SDK static utility | Call code in app | Application-owned facade | Verified call-site/bytecode weaving |
| Monitor runtime-loaded libraries | JVM/agent privileges | Suitable load-time instrumentation | Retransform if needed and supported |
| Enforce policy on vendor microservice on another host | Only control client | Client interceptor/network telemetry | Server access needed to observe internals |
| Intercept a `final` class | Has public interface | JDK interface proxy | Bytecode instrumentation or adapter when appropriate |
| Intervene in a closed module | Limited app privileges | Public API/adapter | Approved module/agent configuration |
| Survive frequent vendor upgrades | Only stable API | Tested facade/adapter | Instrument internals only with maintenance capacity |

**The preferred choice is usually the least invasive option that still meets policy scope.** If public APIs/hooks satisfy requirements, they are typically easier to upgrade than weaving into private implementations.

## 21. Advanced Considerations

### 21.1. Multi-Release JARs and Runtime Variants

Some Java artifacts include different class versions for different Java levels. When inspecting bytecode and building matchers, identify **the class actually selected by the JVM**. Weaving the wrong variant or testing on a different JDK than production can yield false conclusions.

### 21.2. Compiler-Generated Bridge/Synthetic Methods

Generics and polymorphism can cause the Java compiler to generate bridge/synthetic methods. A weaver inspecting bytecode may see more methods than someone reading source expects. If advice applies improperly to both the bridge and the target, duplicate logs or double-counted timings may appear.

There is no universal rule that every weaver filters out such methods automatically; check the tool's model/matchers and test.

### 21.3. Callback-Based Libraries

A vendor library may invoke callbacks supplied by the application. That callback point sits in code **we own**, so advice can sometimes be applied right on the callback to observe events without modifying the vendor JAR.

However, callbacks expose only information provided by the API. They do not turn every internal operation into an observable event.

### 21.4. Asynchronous Libraries

When an API returns `Future` or `CompletableFuture`, method return does not mean internal work is finished. A proxy measuring only the `submit()` call may miss the task's actual execution time later. To measure completion, attach logic to the appropriate stage or use API hooks, preserving context and errors across the lifecycle.

### 21.5. Hot Instrumentation and In-Flight Changes

Redefining or retransforming classes while the JVM runs carries semantic constraints and impacts active frames. Do not assume already-running calls immediately switch to new code; understand runtime contracts for active frames and verify capabilities on the target JVM.

### 21.6. Multiple Transformers Acting on the Same Class

Profilers, coverage agents, security instrumentation, and AOP weavers may all process the same class. **Transformer ordering** and bytecode compatibility after each step can affect results. Observe application order, check for doubled instrumentation or corrupted stack maps/verification, and avoid assuming a transformer runs in isolation.

## 22. Security and Responsibility When Intercepting Unowned Code

Instrumenting libraries is not merely technical. Advice can:

- Access data before the library protects or masks it.
- Log sensitive parameters or tokens.
- Alter authentication/authorization flows.
- Swallow exceptions from security mechanisms.
- Change method outcomes in ways callers do not expect.
- Introduce conflicting dependencies or new code-loading paths.
- Distort audit records or degrade application-wide performance.

Therefore, define **who may edit weaving configuration**, **which modules/classes may be intercepted**, **review/testing standards**, **what logs may retain**, and **how to rollback/disable** during incidents.

A broad pointcut into cryptographic or security libraries can impact critical flows. Do not instrument sensitive components simply because the engine allows it; require a valid purpose, clear scope, and safety verification.

## 23. Self-Practice Exercises

**1.** The app calls an external library through a public interface and only needs to log calls issued by the app. Must the JAR be modified?

Not necessarily. An adapter/proxy or call-site interception in app-owned code can work, provided all intended call paths pass through that boundary.

**2.** A vendor method calls `this.internalMethod()`. Why doesn't a JDK dynamic proxy automatically see that internal call?

Because that call executes directly on the target object without passing through the external proxy created by the app.

**3.** Can a `final` class be observed through a JDK interface proxy?

Yes, if the class implements a suitable interface and the app uses a proxy of that interface. A final class cannot be subclassed in standard Java, yet an interface proxy does not subclass the target.

**4.** A Java agent activates after vendor classes have already loaded. Can we assert those classes will be woven?

No. Check retransformation/redefinition capability, agent config, and whether the classes are modifiable.

**5.** The original JAR shows no advice instructions under `javap`. Does that prove load-time weaving isn't running?

No. Classes can be transformed at load time. Inspect runtime bytecode/reports at the right phase.

**6.** A library lives in a named module that does not open private packages. Can we assume reflection can read every private field?

No. Module encapsulation and access rules can block deep reflection. Use public APIs or authorized configs; bytecode instrumentation is a separate capability, not "automatic permission bypass."

**7.** A Java app calls a vendor service over HTTP. Can AOP in the app see private methods on the server?

No, because that code executes in an external process. We can observe client requests/responses; instrumenting the server requires access and tooling on the server system.

**8.** Why check licenses before redistributing a woven vendor JAR?

Because technical ability to transform does not grant rights to modify or redistribute. Signed artifacts, vendor support, and update obligations can also be affected.

**9.** After upgrading a library, the pointcut remains syntactically valid yet advice disappears. Which causes should be checked?

Changed method signatures, changed loader/module, different class picked at runtime, weaving scope changes, dynamic predicates, calls bypassing proxies, or refactored internal implementations.

**10.** If you want to record one trace per vendor operation, why shouldn't you automatically weave every private helper?

It can create excessive logs and needless overhead; one public operation calls multiple helpers, causing miscounted events. Pick an appropriate business boundary and test advice execution counts.

## 24. Pre-Interception Checklist for External Libraries

- [ ] Identify precisely whether **call or execution** points need interception.
- [ ] Know whether the library runs in the same JVM or an external process.
- [ ] Determine whether only app-side calls or internal operations must be observed.
- [ ] Evaluate source/artifact/runtime ownership and licensing terms.
- [ ] Prefer public hooks, adapters, or proxies when sufficient.
- [ ] Verify the tool supports the needed join point kinds.
- [ ] Verify weaving scope covers the library classes.
- [ ] For load-time weaving, verify class load timing and transformers.
- [ ] For retransformation, check capability and class change limits.
- [ ] Check Java modules, class loaders, and helper loading visibility.
- [ ] Test `final`/`private`/`static`/constructors per the actual mechanism without generalizing.
- [ ] Verify signed JARs, hashes, versions, and provenance if artifacts are modified.
- [ ] Test both proxy calls and direct target calls.
- [ ] Test self-invocation and internal calls if within desired scope.
- [ ] Test overloads, overrides, bridge/synthetic methods, and new vendor versions where relevant.
- [ ] Verify returns, exceptions, causes, and side effects still honor contracts.
- [ ] Avoid logging sensitive data from vendor args/results.
- [ ] Measure overhead on hot paths and under concurrent load.
- [ ] Have rollback or a way to disable instrumentation on errors.
- [ ] Document which classes/join points are covered and which paths remain uncovered.

## 25. References for Specific JVM Capabilities

The sources below describe **Java SE 17 APIs**, not a general specification across all AOP engines:

- [Java 17 — `Proxy`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): interface-based dynamic proxies and module/loader conditions.
- [Java 17 — `ClassFileTransformer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): bytecode transformation at definition/load, redefinition, and retransformation.
- [Java 17 — `Instrumentation`](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): agent instrumentation, capabilities, and retransformation limits.
- [Java 17 — `java.lang.instrument` Package](https://docs.oracle.com/en/java/javase/17/docs/api/java.instrument/java/lang/instrument/package-summary.html): agent mechanisms and related configuration.

When applying a real AOP tool, consult **that tool's official documentation** on pointcuts, join point kinds, advice ordering, weaving scope, and bytecode compatibility.

## 26. Conclusion

**Code ownership limits are not identical to interception capability limits.** Behavior of external libraries can be observed via wrappers, proxies, call-site weaving, bytecode transformation, or instrumentation—yet each option demands a different level of control over call paths, loaded classes, artifacts, or runtimes.

To make the right choice, always clarify three boundaries:

1. **Technical boundary:** which points actually belong to the join point model and weaving scope.
2. **Control boundary:** does the application own call sites, class loaders, the JVM, artifacts, or only public APIs.
3. **Responsibility boundary:** licenses, security, compatibility, vendor support, and business behavior while advice runs.

The best approach is **the least invasive one that satisfies required scope**, verifiable with positive/negative tests, version-traceable, and free from the assumption that a pointcut automatically controls all external code.
