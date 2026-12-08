# Source Compatibility, Binary Compatibility, and Maintenance Cost

## 1. Why are structural changes via aspects a compatibility issue?

In **Aspect-Oriented Programming (AOP)**, pointcuts select *join points* and advice adds behavior when those points occur. Some AOP models also support **structural crosscutting** via *introduction/inter-type declarations*: a group of types can receive additional interfaces, methods, fields, or declarative relationships. This avoids editing many classes repetitively, while simultaneously changing **the contract seen by source code, bytecode, linkers, reflection, and dependent modules**.

For example, an introduction applied to `Order`, `Invoice`, and `Shipment`:

~~~text
BEFORE:
  Order                 Invoice               Shipment
  (no Trackable)        (no Trackable)        (no Trackable)

STRUCTURAL ASPECT, if supported by tool:
  introduce Trackable
  introduce trackingId(): String

AFTER PROPER WEAVING:
  Order implements Trackable
  Invoice implements Trackable
  Shipment implements Trackable
~~~

The descriptive lines above are **conceptual pseudocode**, not syntax supported by every AOP tool. If the mechanism only creates a **wrapper/proxy implementing the new interface**, the original class itself does not change. That is a proxy object with a broader contract, different from an introduction woven directly into the class.

When releasing changes, four independent questions must be answered:

1. **Source compatibility:** does old client source recompile against the new API without edits?
2. **Binary compatibility:** do old client `.class` files continue to link and call the new API?
3. **Behavioral (semantic) compatibility:** do results, exceptions, side effects, method selection, and pointcut/advice order preserve the contract?
4. **Tooling and operational compatibility:** are the right woven artifact, classloader, compiler, reflection, serializer, and deployment lifecycle in place?

An update can be **source-compatible, binary-compatible, yet still behavior-breaking**. Another change can be **source-breaking and binary-breaking**. Therefore, a "green build" or "no source edits" is not enough to conclude safety.

## 2. Behavioral crosscutting differs from structural crosscutting

**Behavioral crosscutting** adds behavior at a join point:

~~~text
BEFORE execution(pay): record trace
AROUND execution(pay): authorize -> proceed -> metrics
AFTER THROWING: observe exception
~~~

This is conceptual code. The actual mechanism may use proxies or bytecode weaving. A behavioral weaver modifies instructions inside the classfile yet **does not necessarily add public APIs/members**.

**Structural crosscutting** expresses changes to a type or declarations:

~~~text
INTRODUCE interface Trackable into selected types
INTRODUCE method trackingId() with signature and implementation
~~~

The distinguishing line is not "whether the `.class` file was modified." Both kinds of intervention can modify bytecode. The distinction is **execution contract at a join point** versus **shape/relationships of a type**.

An advice having a counter field `invocations` on the advice object does not mean the target class gained an introduced field. A dynamic proxy implementing `Tagged` likewise does not turn the raw target into `Tagged`; you must check **the right object**.

## 3. Compatibility concepts table

| Level | What to check | Failure mode or change |
| --- | --- | --- |
| Source | Old client source recompiles against new library/aspect | `cannot find symbol`, ambiguous overload |
| Binary | Old client `.class` resolves owner/method/field descriptors | `NoSuchMethodError`, `NoSuchFieldError` |
| Type/linkage | Runtime kind, hierarchy, access, loaders match | `IncompatibleClassChangeError`, `IllegalAccessError`, `ClassCastException` |
| Semantic | Caller receives right value/exception, target runs right count | Different overload, advice retry, result transformation |
| Reflection | Methods, fields, interface set, annotations are right | Serializer/ORM discovers new property |
| Serialization | Old/new data interact per contract | Schema drift, `serialVersionUID` |
| Build | Compiler/weaver/IDE are consistent | Compiled against woven, run against raw |
| Deployment | Runtime loads right version and defining classloader | Different JAR version, late-installed agent |

Compatibility is always stated **relative to which client and in what context**. "The new version is compatible" is an underspecified claim without saying whether source, binary, data, or behavior is preserved.

## 4. Source compatibility: does the same source still compile?

Consider a v1 library:

~~~java
public final class PublicApi {
    public String id() { return "id-v1"; }
    public String render(Object input) { return "Object-v1"; }
}
~~~

Client:

~~~java
PublicApi api = new PublicApi();
api.id();
api.render(null);
~~~

In v1, `render(null)` selects `render(Object)` because only that overload exists. V2 adds:

~~~java
public String render(String input) {
    return "String-v2";
}
~~~

When compiling the **same client source** against v2, the compiler knows `String` is more specific than `Object` and may choose `render(String)`. The client did not edit source, yet execution path and result changed.

**Source compatibility does not promise preserving overload binding and semantics after recompilation.** If two overloads have no clear most-specific choice — for instance `render(String)` and `render(Integer)` with a `null` call matching both — ambiguity can arise.

An introduction adding methods en masse across many classes can cause this exact phenomenon without developers editing any call sites.

### 4.1. Adding an interface is not always harmless

If a structural aspect introduces an interface with abstract methods onto many classes, a compiler handling that contract must ensure suitable implementations. If adding default methods to different interfaces causes collisions, a type may require explicit resolution. Introducing a method matching the erasure of a generic method can also cause a name clash.

Do not apply a mechanical rule "adding is always source-compatible." Always test actual **client sources** and **implementors**.

## 5. Binary compatibility: do the same `.class` files still link?

When compiling Java, the client emits symbolic references in bytecode. Methods are not identified solely by name; the JVM also uses **owner, name, and descriptor**.

Sample descriptors:

~~~text
id():String        -> ()Ljava/lang/String;
render(Object)     -> (Ljava/lang/Object;)Ljava/lang/String;
render(String)     -> (Ljava/lang/String;)Ljava/lang/String;
~~~

**JVM method descriptors include the return type.** Thus changing return type or parameter types can invalidate the descriptor that old binaries need, even if the method name stays the same. Java source overload resolution occurs at compile time; old binaries do not automatically pick a new overload upon library updates.

Common errors:

| Runtime error | Suggested cause |
| --- | --- |
| `NoSuchMethodError` | Binary references a method/descriptor that no longer resolves |
| `NoSuchFieldError` | Field symbolic reference no longer exists |
| `IncompatibleClassChangeError` | Incompatible change to class/interface or instance/static expectation |
| `IllegalAccessError` | Access after update is no longer legal for the binary |
| `AbstractMethodError` | Invocation needs concrete implementation yet runtime lacks it |
| `NoClassDefFoundError` | Required class cannot be found/defined at runtime |
| `ClassCastException` | Runtime object does not satisfy type cast by caller, possibly due to wrapper/loader |

These are **examples of failure modes**, not a 1-to-1 mapping from one error to one exact change. Inspect descriptors, class hierarchy, classpath, and classloaders before attributing cause.

**A binary can load successfully and only fail when touching the old method**. Thus tests that merely start the program without invoking critical public methods are insufficient.

## 6. Java 17 experiment: one client, three library versions

The experiment tests both directions:

- Keep **`Client.class` compiled against v1** and run against libraries v1/v2/v3.
- Keep **`Client.java` unedited** while recompiling against v2 and attempting compilation against v3.

Results show **source, binary, and behavior are not equivalent**. This is a pure Java ABI experiment; it does not pretend `javac` has a structural weaver. However, introductions in an AOP engine must respect these linkage principles if clients were compiled against the woven contract.

### 6.1. Library v1 — `PublicApi.java`

~~~java
public final class PublicApi {
    public String id() { return "id-v1"; }
    public String render(Object input) { return "Object-v1"; }
}
~~~

### 6.2. Library v2 — same binary name, added overload

~~~java
public final class PublicApi {
    public String id() { return "id-v2"; }
    public String render(Object input) { return "Object-v2"; }
    public String render(String input) { return "String-v2"; }
}
~~~

### 6.3. Library v3 — removed `id()` method

~~~java
public final class PublicApi {
    public String render(Object input) { return "Object-v3"; }
    public String render(String input) { return "String-v3"; }
}
~~~

### 6.4. Client used across all three stages

~~~java
public final class Client {
    public static void main(String[] args) {
        PublicApi api = new PublicApi();
        try {
            System.out.println("ID " + api.id());
        } catch (NoSuchMethodError error) {
            System.out.println("LINKAGE NoSuchMethodError id()");
        }
        System.out.println("RENDER " + api.render(null));
    }
}
~~~

This is **real runnable code** when compiled in an appropriate directory. Catching `NoSuchMethodError` is solely to make the experiment clear, **not a production handling pattern**. If production hits a linkage error, fix the dependency/artifact/ABI rather than silently swallowing errors.

### 6.5. PowerShell script reproducing everything and cleaning up temp data

Requires Windows PowerShell 5.1+ and JDK 17+ with `javac`/`java` on PATH. The script writes 4 source files to a temp directory, builds 3 library versions and 2 client versions, runs them, and verifies the expected compilation failure. All commands use temp paths; nothing in the project is modified.

~~~powershell
$ErrorActionPreference='Stop'
$root=Join-Path $env:TEMP ('aop-compat-'+[guid]::NewGuid().ToString('N'))
$enc=New-Object System.Text.UTF8Encoding($false)
try {
  foreach($dir in @('src-v1','src-v2','src-v3','src-client','v1','v2','v3','client-v1','client-v2','client-v3')) {
    [void](New-Item -ItemType Directory -Force -Path (Join-Path $root $dir))
  }
  function Put([string]$relative,[string]$value) {
    [IO.File]::WriteAllText((Join-Path $root $relative),$value,$enc)
  }
  Put 'src-v1/PublicApi.java' @'
public final class PublicApi {
    public String id() { return "id-v1"; }
    public String render(Object input) { return "Object-v1"; }
}
'@
  Put 'src-v2/PublicApi.java' @'
public final class PublicApi {
    public String id() { return "id-v2"; }
    public String render(Object input) { return "Object-v2"; }
    public String render(String input) { return "String-v2"; }
}
'@
  Put 'src-v3/PublicApi.java' @'
public final class PublicApi {
    public String render(Object input) { return "Object-v3"; }
    public String render(String input) { return "String-v3"; }
}
'@
  Put 'src-client/Client.java' @'
public final class Client {
    public static void main(String[] args) {
        PublicApi api = new PublicApi();
        try {
            System.out.println("ID " + api.id());
        } catch (NoSuchMethodError error) {
            System.out.println("LINKAGE NoSuchMethodError id()");
        }
        System.out.println("RENDER " + api.render(null));
    }
}
'@
  foreach($i in 1..3) {
    & javac --release 17 -encoding UTF-8 -d (Join-Path $root "v$i") (Join-Path $root "src-v$i/PublicApi.java")
    if($LASTEXITCODE -ne 0){throw "compile v$i failed"}
  }
  & javac --release 17 -encoding UTF-8 -cp (Join-Path $root 'v1') -d (Join-Path $root 'client-v1') (Join-Path $root 'src-client/Client.java')
  if($LASTEXITCODE -ne 0){throw 'compile client-v1 failed'}
  Write-Output 'RUN existing client + v1'
  & java -cp ((Join-Path $root 'client-v1')+';'+(Join-Path $root 'v1')) Client
  if($LASTEXITCODE -ne 0){throw 'run client+v1 failed'}
  Write-Output 'RUN existing client + v2'
  & java -cp ((Join-Path $root 'client-v1')+';'+(Join-Path $root 'v2')) Client
  if($LASTEXITCODE -ne 0){throw 'run client+v2 failed'}
  & javac --release 17 -encoding UTF-8 -cp (Join-Path $root 'v2') -d (Join-Path $root 'client-v2') (Join-Path $root 'src-client/Client.java')
  if($LASTEXITCODE -ne 0){throw 'compile client-v2 failed'}
  Write-Output 'RUN rebuilt client + v2'
  & java -cp ((Join-Path $root 'client-v2')+';'+(Join-Path $root 'v2')) Client
  if($LASTEXITCODE -ne 0){throw 'run new client+v2 failed'}
  Write-Output 'RUN existing client + v3'
  & java -cp ((Join-Path $root 'client-v1')+';'+(Join-Path $root 'v3')) Client
  if($LASTEXITCODE -ne 0){throw 'run client+v3 failed'}
  $ErrorActionPreference='Continue'
  $diagnostic=& javac --release 17 -encoding UTF-8 -cp (Join-Path $root 'v3') -d (Join-Path $root 'client-v3') (Join-Path $root 'src-client/Client.java') 2>&1
  $status=$LASTEXITCODE
  $ErrorActionPreference='Stop'
  if($status -eq 0){throw 'recompile unexpectedly succeeded'}
  Write-Output 'RECOMPILE original source + v3 FAILED (expected)'
  Write-Output 'ALL COMPATIBILITY CHECKS PASSED'
}
finally {
  if(Test-Path -LiteralPath $root) { Remove-Item -LiteralPath $root -Recurse -Force }
}
~~~

Output **verified by compiling and running with JDK 17**:

~~~text
RUN existing client + v1
ID id-v1
RENDER Object-v1
RUN existing client + v2
ID id-v2
RENDER Object-v2
RUN rebuilt client + v2
ID id-v2
RENDER String-v2
RUN existing client + v3
LINKAGE NoSuchMethodError id()
RENDER Object-v3
RECOMPILE original source + v3 FAILED (expected)
ALL COMPATIBILITY CHECKS PASSED
~~~

### 6.6. Reading the four cases

1. **V1 binary + V1 library:** `id()` exists; `render(null)` compiled to `render(Object)`, yielding `Object-v1`.
2. **V1 binary + V2 library:** the symbolic reference for the `render(null)` call in the old binary remains `render(Object)`, yielding `Object-v2`; the new `String` overload does not alter old bytecode.
3. **Rebuilt client source + V2 library:** `javac` sees the added `render(String)` and chooses the more specific overload, yielding `String-v2`. Source still compiles, **behavior changed**.
4. **V1 binary + V3 library:** the binary calls `id()` which was removed, raising `NoSuchMethodError`; the lesson's catch block prints the error name. Recompiling client source against v3 fails due to missing `id()`.

The experiment clarifies a core issue when versioning a structural aspect: **an introduction adding an overloaded member might not break old binaries yet alter client behavior upon rebuild**. Conversely, removing a member that compiled clients depend on can break both.

## 7. How an interface/method introduction affects compile time and runtime

Suppose `Order` initially does not implement `Trackable`.

~~~text
RAW:
  Order implements BusinessEntity

WRAPPER:
  OrderProxy implements BusinessEntity, Trackable
  Raw Order class stays unchanged

WOVEN (if supported by tool):
  Order implements BusinessEntity, Trackable
  method trackingId() lives in the woven class
~~~

**Do not equate a wrapper with a woven target class.** If a caller holds raw `Order`, casting to `Trackable` does not succeed merely because another proxy has that interface. If the source compiler is not given the introduced type contract, it also will not allow `new Order().trackingId()`.

### 7.1. Downstream source code must see the contract

Determine:

- Is the introduction applied at compile time, binary weaving, or load time?
- Does the client's compiler see **raw source**, **woven classfile**, **generated declarations**, or an explicit interface API?
- Do IDEs, incremental builds, and language servers understand the new information?
- Does the running module use the exact artifact it compiled against?
- Can another module use a raw JAR and produce a different type identity?

**Client compiling against the woven API yet running the raw JAR** is a mismatch prone to linkage/runtime errors; it cannot be solved by unit testing advice logic alone.

### 7.2. When an old binary runs on a new woven class

If members needed by the old binary remain intact, calls may run. However, the introduced interface can alter behavior unintentionally: `instanceof Trackable` starts returning true; reflective serializers see new getters; behavioral pointcuts may match new methods.

### 7.3. When a new binary runs on an old raw class

A newly compiled client calling `Order.trackingId()` can error if runtime loads raw `Order` lacking the method. This is an **artifact compatibility bug**, not necessarily wrong business code. Test both **new-client + expected woven artifact** and **old-client + new woven artifact**.

## 8. Structural change matrix and risk levels

The table is **testing guidance**; exact rules also depend on JLS, JVM, and the AOP model.

| Change | Source risk | Binary risk | Additional issues |
| --- | --- | --- | --- |
| Add method with new name | Usually low if no conflict | Usually preserves old references | API discovery/reflection changes |
| Add overload | Source may compile yet binding shifts or becomes ambiguous | Old descriptors usually stay | Semantic drift on recompile |
| Remove/rename old member | Old clients may fail to compile | Possible `NoSuchMethodError`/`NoSuchFieldError` | Migration |
| Change return/parameter types | Source calls or assignments may fail | Descriptors change | Bridges/generics |
| Flip instance <-> static | Invocation style changes | Possible `IncompatibleClassChangeError` | Inheritance semantics |
| Narrow visibility | Compilation access errors | Possible `IllegalAccessError` | Module boundaries |
| Add interface | Type checking/method conflicts | Depends on resolution/hierarchy | `instanceof`, overloads, reflection |
| Add abstract method to interface | New implementors may need updates | Possible error when calling on old implementors | Default/abstract semantics |
| Add default method | Some cases fail recompilation | Can change method resolution | Diamond conflicts |
| Add field | Usually minor effect on old source references | Old field descriptors usually stay | Serialization, ORM |
| Add interface on proxy | Raw target source unchanged | Callers must hold right wrapper | Object identity, aliasing |
| Weave before/after keeping method descriptors | Source API usually unchanged | Linkage can remain | Exceptions/performance/side effects |
| Change class hierarchy | Can alter casts/overloads | Possible method/class resolution errors | Dispatch and binary identity |

Do not infer from "they are all additive changes" that a migration is safe for **all** clients. Know overloads, inheritance graphs, raw/woven artifacts, and observation points.

## 9. Weaving mechanisms and JVM class schema limits

A structural declaration can be applied before the JVM defines the class:

~~~text
Source or existing binary
         |
         +-> compile-time / binary weaving
         +-> load-time transform (before defineClass)
         |
         v
      JVM class definition + verification
         |
         v
      Class objects / instances
~~~

A Java agent can transform bytecode, yet **redefining/retransforming an already-defined class** via the standard Instrumentation API has limits on **schema changes**: you cannot freely add/remove methods/fields, change signatures, or alter inheritance. Do not infer from the ability to change method bodies at runtime that an interface can be hot-added to any loaded class.

### 9.1. Build-time and load-time carry different risks

- **Build-time weaving:** easier to verify the woven artifact before publishing, yet requires managing compilers, caches, and artifact provenance.
- **Load-time weaving:** more flexible at class load, yet depends on transformer/agent startup, classloaders, class definition order, and runtime policies.
- **Runtime proxy:** does not alter target class schema, yet only calls through the proxy and the proxy's contract are intercepted.
- **Existing loaded class:** direct structural schema changes may be unsupported, so restart/redeploy may be needed.

**Class definition**, **class initialization**, **aspect instantiation**, and **advice invocation** are four distinct milestones; do not conflate them.

### 9.2. Defining classloader is part of type identity

The same binary class name created by two different defining classloaders can be two distinct runtime types. In plugin systems, module A might have woven `Order` while module B has raw `Order`; casting or reflective matching may behave unexpectedly.

When debugging, log **binary name + defining classloader + artifact hash/version**, not just the class name.

## 10. Reflection and API discovery can silently change behavior

A structural introduction adding `getAuditId()` or field `auditId` can be discovered by reflection tools:

- JSON serializers pick up the new property by convention.
- ORM mappings scan the new field/getter.
- Plugin registries detect the newly added interface.
- Schema generators pick up new methods/annotations.
- RPC endpoint scanners may treat the new interface as endpoints.
- Observability tools may count methods/annotations differently.

Not every framework reacts identically; that depends on configuration. However, **reflective surface** is an important contract alongside source/binary compatibility.

### 10.1. Check the exact class

- Raw `Core.class`: members actually declared by the raw class.
- `proxy.getClass()`: interfaces/methods of the proxy.
- Woven `Core.class`: the type modified by the engine, if any.
- Static type against which the client compiled: may not know an introduced method.

`getMethods()` lists public methods per reflection rules, including inherited public methods; `getDeclaredMethods()` lists methods **declared directly** in the class. Do not merely count methods and treat it as proof of right weaving; compilers also emit synthetic/bridge methods.

### 10.2. Bridge and synthetic methods

With generic overrides, the compiler can emit bridge methods to preserve method dispatch after erasure. A weaver can also add synthetic helpers. When comparing public ABIs, inspect method descriptors and flags rather than assuming "two methods with the same name means the introduction ran twice."

## 11. Serialization compatibility and data schemas

An introduced field/property can alter serialized data even while binary callers still run. For Java native serialization, if a class uses a default-computed `serialVersionUID`, changing class shape can alter the version UID; even a fixed `serialVersionUID` **does not make every data schema change safe**.

Cases to test:

- Serialized data from an old version read by the new version.
- New data read by the old version if rollback/older clients are required.
- Whether the newly introduced property has appropriate defaults/backfill.
- Whether a new getter leaks secrets or creates cycles in the object graph.
- Whether an ORM maps the new field unexpectedly.
- Whether changed binary class names/type hierarchies affect the serializer.
- Whether external JSON schemas/protocol compatibility have separate policies.

**Compatibility of persisted data differs from compatibility of method invocations.** Simply testing `javac` and `java` does not prove schema migration is right.

## 12. Introduced members and collisions with existing structure

### 12.1. Name collision

If a target already declared `trackingId()` with its own meaning, while an aspect introduces a different `trackingId()`, two implementations cannot fight over the same contract without a specific rule. Some tools report a conflict; some have specific precedence or visibility rules.

**Good design:** narrow type selectors, give members domain-meaningful names, write positive/negative tests, and fail builds on unresolved collisions.

### 12.2. Generic erasure

`List<String>` and `List<Integer>` share the same erased raw type `List`. Never assume two introduced methods differing only in generic type arguments create valid overloads. Inspect both generic signature metadata and JVM descriptors.

### 12.3. Interface default methods

Adding a new interface can make an object satisfy a capability that other libraries discover automatically. If two defaults with the same signature compete along the hierarchy, compiler/runtime must have valid resolution. Individual engines may restrict introductions; never claim adding interfaces is unconditional.

### 12.4. Visibility, modules, and `final`

A subclass proxy cannot subclass a normal Java `final` class, whereas bytecode weaving into a method body and altering type relationships are different mechanisms. Java modules, package accessibility, private members, verifier, and classloader constraints all require evaluation.

Do not generalize a limitation of proxies into assuming every form of weaving shares the exact same limit.

## 13. Binary surface when structural weaving changes or is withdrawn

Once an introduced API has been used by compiled clients, it becomes a **real API** for those clients, even if `Order.java` source does not explicitly declare it.

If a new version:
- Removes the `trackingId()` introduction;
- Leaves the method only on a proxy instead of the woven target;
- Changes return type or field type;
- Alters target selectors so some classes no longer receive the introduction;

then **old client binaries may reference a vanished API**. Errors might surface only on a rare call path in real production.

Principle: **public introductions must be versioned just like public source methods**. They are not "private" merely because they live in an aspect file.

## 14. Maintenance: fewer lines of boilerplate do not mean lower total cost

A structural aspect can replace hundreds of source edits, yet carries additional costs:

1. **Discoverability:** opening `Order.java` does not show methods present in the woven class.
2. **Tooling:** IDEs/compilers/static analysis must understand introductions.
3. **Build:** weaving steps, source generation, incremental caches, and dependency graphs must be exact.
4. **Testing:** extra source/binary/reflective and woven/raw artifact tests.
5. **Debugging:** stack traces involve proxies, synthetic methods, or classloader mismatches.
6. **Deployment:** agent/load ordering and artifact versions must be verified.
7. **Versioning:** clients can compile against introduced methods not directly visible in the library source.
8. **Onboarding:** new developers must understand crosscutting type contracts and join-point behavior.
9. **Migration:** switching AOP engines or withdrawing an introduction requires compatibility shims.
10. **Security/data contracts:** new interfaces can expose capabilities and serializer properties.

Conversely, benefits are real when many types need **one consistent contract**, rules sit in one place, compilers/weavers are reliable, and the test suite is controlled.

### 14.1. Qualitative cost evaluation framework

~~~text
Total maintenance cost ≈
  initial implementation
+ weaving/build/IDE maintenance
+ compatibility verification
+ debugging and observability
+ deployment/rollback costs
+ future migration costs
− duplicated declarations removed
− consistency errors prevented
~~~

This is merely a **mental model**, not a universal quantitative formula. The key factor is the **blast radius** of an introduction: selecting all types in a broad package can automatically expand as new classes appear.

### 14.2. The same concern may use an adapter instead of an introduction

If only one API boundary needs `Tagged`, a wrapper implementation of `Tagged` can be easier to maintain. If the entire codebase genuinely requires `Order` at the type level to satisfy `Trackable` and compiler/tooling support is solid, structural introduction can pay off.

Do not choose weaving when direct source edits or composition are simpler, yet do not dismiss the benefits of a well-controlled crosscutting contract.

## 15. Designing migration for an introduced API

To rename `trackingId()` to `traceId()`, **immediately removing** the old method risks breaking client source and binaries.

A transition strategy can keep the old method and forward:

~~~java
interface Trackable {
    String traceId();

    @Deprecated
    default String trackingId() {
        return traceId();
    }
}
~~~

This is a valid Java fragment illustrating **API deprecation**, not a guarantee that every client compiled against introduced `Order.trackingId()` will link. Check the **old binary owner/descriptor**: a default method on an interface may or may not satisfy old call sites depending on method resolution and where the method was originally introduced. Sometimes a delegating method matching the old contract must remain directly on the woven class.

Transition steps:

1. Publish the new contract.
2. Retain a compatibility shim of the old member if feasible.
3. Build old clients and run against the new artifact.
4. Update clients across releases.
5. Monitor usage of the deprecated API.
6. Remove only after consumers migrate or version policy permits a breaking change.
7. Document rollback steps for both code and serialized data.
8. If dropping weaving, migrate to explicit interfaces/adapters or source declarations capable of preserving the ABI.

## 16. Required testing matrix

| Group | Specific tests |
| --- | --- |
| Source | Recompile old client source against new woven API |
| Binary | Run old client `.class` against new library |
| Overload | `null`, generic/primitive overload selection and ambiguity |
| Introduction | `instanceof`, method/field signatures, visibility |
| Negative coverage | Unselected classes do not receive interface/members |
| Reflection | `getMethods`, `getDeclaredMethods`, `isAssignableFrom` |
| Serialization | Old data -> new version, new data -> old version if required |
| Behavioral | Advice ordering, exceptions, retries, cached results, side effects |
| Proxy | Clients going through proxy vs raw target; self-invocation |
| Weaving | Right woven classfile, agent/classloader at right phase |
| Deployment | No mixing raw/woven JARs, version mismatches |
| Rollback | Woven -> raw, removed APIs, data schema compatibility |
| Concurrency | Introduced state is thread-safe with proper lifecycle |
| Build | IDE/CLI see the same API; incremental builds avoid stale outputs |

**Both positive and negative coverage are mandatory.** Asserting `Order` has `Trackable` is insufficient; `SecretToken` or unrelated types might accidentally receive it from an overly broad pattern.

### 16.1. Do not mock away what needs testing

Unit testing behavioral advice by calling the handler method directly does not prove the structural weaver ran. Similarly, testing a proxy implementing a new interface does not prove the raw target class itself was structurally altered.

Integration tests must exercise the **real artifact/runtime mechanism** as far as practical.

## 17. Using `javap` and ABI snapshots to spot differences

The JDK provides `javap` to inspect method signatures/descriptors:

~~~bash
javap -p -s PublicApi
~~~

To compare the three libraries in the example, set classpath to each library directory; inspect `id()Ljava/lang/String;` and the two overloads `render(...)Ljava/lang/String;`.

An ABI baseline can record:

~~~text
PublicApi:
  id()Ljava/lang/String;
  render(Ljava/lang/Object;)Ljava/lang/String;
~~~

The new version adds:

~~~text
  render(Ljava/lang/String;)Ljava/lang/String;
~~~

Removing `id()` in a later version is a breaking ABI diff. If using structural weaving, **snapshot the ABI of woven classfiles**, not just raw source. Automated compatibility checks can be added to CI, yet behavior must still be tested.

### 17.1. Build provenance

When `NoSuchMethodError` appears, determine:

- Method owner/name/descriptor requested by the client.
- Which library version the client compiled against.
- Which classfile runtime loaded.
- Woven or raw artifact?
- Which defining classloader?
- Did the weaver/agent run before `defineClass`?
- Does the module/classpath contain both versions?
- Did aspect type selectors exclude the class from introduction?

Do not rush to "add a try/catch" or bump timeouts; this is a compatibility or deployment bug that must be fixed at the source.

## 18. Behavioral compatibility is also affected by structural changes

When introducing new methods/interfaces, behavioral aspects may:

- Match the new method due to overly broad pointcuts.
- Record new audit events for a call that previously did not exist.
- Increase metrics counts from added synthetic/bridge methods.
- Alter advice precedence if the introduced method adds a layer.
- Cause serializers/reflection to invoke introduced getters and trigger side-effecting code.
- Cause an `instanceof` branch to start executing.
- Allow callers to invoke a capability carrying security risks.

Hence checking structural ABI alone **is not enough**. Test behavioral side effects, exception propagation, timing, and unselected objects.

### 18.1. Binary compatibility can hold while behavior changes

In the v1/v2 experiment, old `Client.class` still runs with v2; `render(Object)` exists, so the ABI call is not lost. Yet its implementation changed from `Object-v1` to `Object-v2` even with an unchanged signature. An advice inserting retries could even execute the target twice and produce duplicate side effects.

**A binary-compatible library is not necessarily a library preserving business obligations.**

## 19. Common misconceptions

1. **"Green source compilation means old binaries will definitely run."** No; run old binaries.
2. **"Old binaries running means rebuilt source picks the same overload."** No; overload resolution happens at compile time.
3. **"Adding methods is always safe."** Overload ambiguity and semantic drift can happen.
4. **"Fewer lines of code always lowers maintenance cost."** Weaving/build/compatibility carry their own costs.
5. **"An introduction is just a before advice."** No; it alters the type's contract if the engine truly supports it.
6. **"Every bytecode weaving tool alters type hierarchies."** No; behavioral weaving may only modify instructions.
7. **"Proxy implements `Tagged` means target implements `Tagged`."** No.
8. **"The client compiler automatically sees methods woven later."** Not without type information/tooling.
9. **"`NoSuchMethodError` can be caught like a validation error."** It is a linkage error, not normal business policy handling.
10. **"Matching method name alone suffices."** The JVM uses owner/descriptors/access/kind.
11. **"Return types are not in JVM descriptors."** False.
12. **"One class name always means one runtime type."** There is also the defining loader.
13. **"Hot reload can add any field/interface to loaded classes."** Instrumentation schemas have limits.
14. **"Testing raw artifacts suffices for woven production."** No.
15. **"Introducing getters does not affect serializers."** It can alter property discovery.
16. **"A new default method cannot cause conflicts."** False in matching hierarchies.
17. **"Keeping `serialVersionUID` makes every schema change safe."** No.
18. **"ABI passing means advice behavior passes."** No.
19. **"Changing a method in an aspect is not a public API change."** If clients call introduced members, they are real APIs.
20. **"Changing loaders does not affect casting."** Runtime identity depends on loaders.
21. **"A module compiled woven and another compiled raw are equivalent."** No.
22. **"A broad structural rule won't affect new classes."** It can automatically match added classes.
23. **"Removing a structural weaver just removes a dependency."** Client APIs, artifacts, and reflection still depend on it.
24. **"Adding an interface does not change behavior."** `instanceof`, dispatch, and reflection can change.
25. **"Testing only new clients against the new library suffices."** Old-client/new-library catches binary compatibility bugs.
26. **"Delete old methods right away once deprecated."** Old binaries may still need them.
27. **"Wrapper and woven target have the same identity."** They are usually different objects or types.
28. **"Source compatibility guarantees serializer schemas."** No.
29. **"Running error-free at startup means ABI is safe."** A missing method may only resolve when called.
30. **"A single `instanceof` test proves structural introduction works."** You also need accuracy of selected/unselected types, descriptors, and toolchain.

## 20. Self-check questions

**Question 1.** How does source compatibility differ from binary compatibility?  
**Answer:** Source asks whether old source can recompile; binary asks whether old compiled clients resolve/run against the new library.

**Question 2.** V2 adds `render(String)`; does a client binary compiled against v1 automatically call the new overload?  
**Answer:** No, the old call's descriptor remains `render(Object)`.

**Question 3.** Why does rebuilding old client source against v2 print `String-v2`?  
**Answer:** `javac` selects the more specific `String` overload when passing `null`.

**Question 4.** V3 removes `id()`; what error can old client binaries hit?  
**Answer:** `NoSuchMethodError` when the call needs the old method.

**Question 5.** Does adding an interface to a proxy add that interface to the raw target class?  
**Answer:** No, only the proxy object carries that contract.

**Question 6.** Why can a source compiler not directly call a new method if it hasn't seen the introduction yet?  
**Answer:** The compiler needs type information at compile time, and does not automatically know methods woven later.

**Question 7.** Should reflection be checked when structural introduction adds fields/getters?  
**Answer:** Yes, because serializers/ORMs/schema scanners can observe the change.

**Question 8.** Does a fixed `serialVersionUID` guarantee old and new data are always compatible?  
**Answer:** No; there are still type/field/schema and custom serialization contracts.

**Question 9.** Can an already-loaded class reliably hot-add fields via the standard Java Instrumentation API?  
**Answer:** No; schema changes in redefinition/retransformation are restricted.

**Question 10.** Why might two classes with the same name fail to cast between two plugins?  
**Answer:** Different defining classloaders create distinct runtime type identities.

**Question 11.** Can an ABI be preserved while still breaking behavioral contracts?  
**Answer:** Yes, e.g., changing implementations, adding retry advice, or selecting a different overload upon recompilation.

**Question 12.** Before removing an introduced `trackingId()`, what must be done?  
**Answer:** Check consumers, keep a compatibility shim if feasible, test old binaries, and plan migration/rollback.

## 21. Checklist before releasing a structural aspect

- [ ] Identify selected types and types **not** selected.
- [ ] Document new members/interfaces/fields with descriptors, visibility, and lifecycle.
- [ ] Check collisions in names, generics erasure, defaults, inheritance, and access.
- [ ] Identify at what stage compilers/source processing see the introduction.
- [ ] Build old consumer source against the new woven artifact.
- [ ] Run old compiled clients against the new woven artifact.
- [ ] Test overload selection after recompilation.
- [ ] Diff the public ABI of woven artifacts, not just raw source.
- [ ] Test `instanceof`/reflection on the exact proxy or target class.
- [ ] Test serializers/ORMs and previously released data.
- [ ] Check whether the new aspect causes behavioral pointcuts to match extra methods.
- [ ] Check exceptions/results/side effects of existing calls.
- [ ] Ensure the CI artifact matches the release artifact.
- [ ] Do not mix mismatched raw/woven JAR versions in classpath/module path.
- [ ] Verify load-time transformers/agents run before class definition if needed.
- [ ] Check application classloader/module boundaries.
- [ ] Review concurrency if introduced fields hold mutable state.
- [ ] Document deprecation/migration paths for altered public APIs.
- [ ] Have a rollback plan for both code and data schemas.
- [ ] Monitor linkage errors/serializer changes after deployment.

## 22. Summary

**Source compatibility, binary compatibility, behavioral compatibility, and maintenance cost** are distinct evaluation axes when AOP alters structure. An introduction can supply contracts across many types, yet also introduces risks of method collisions, raw/woven artifact drift, JVM linkage errors, shifted overload selection, and reflection/serialization exposing new APIs. A proxy extending interfaces only for the **proxy** does not mean the target class was transformed.

The Java 17 experiment demonstrates: old client binaries **preserve descriptors** when a library adds overloads; recompiling the same source can pick a different overload; removing old methods causes `NoSuchMethodError` and source compilation failure. Therefore, when managing structural AOP as a public API, **test old clients in both source and binary forms against the new artifact**, while checking behavioral regressions, classloaders, reflective surfaces, and rollback capability.

An aspect's value lies in intentionally modularizing concerns, not altering the program without taking responsibility for compatibility. **Good design makes clear who sees the new type contract, when it exists, and its operational cost across release lifecycles.**