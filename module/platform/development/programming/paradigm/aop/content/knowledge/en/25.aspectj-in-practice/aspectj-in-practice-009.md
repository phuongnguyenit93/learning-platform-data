# Inter-Type Declarations and Build-Time Rule Checking in AspectJ

## 1. Why Can AOP Change Program Structure Too?

AOP is commonly introduced through pointcuts and advice: selecting an execution point and running extra behavior before, after, or around it. That is **dynamic crosscutting**: the program executes additional logic at runtime without necessarily altering data type structures.

**AspectJ** also provides **static crosscutting**, performed during compilation or weaving. Two prominent capability groups:

1. **Inter-type declarations (ITDs):** an aspect can introduce methods, fields, constructors, or inheritance/interface-implementation relationships into other types. Those members become part of the type structure in the woven code.
2. **Build-time rule declarations (`declare error` / `declare warning`):** an aspect describes join points that the build process must warn about or reject, such as forbidding the UI layer from calling storage APIs directly.

These two techniques serve different purposes yet both allow expressing an architectural decision centrally. Advice runs only when a join point executes; ITDs and `declare error`/`warning` checks act on **types or the build/weave process**.

For example, a `Shipment` class initially does not declare interface `Described`. An aspect can add `implements Described` and a `describe()` method, after which woven code can invoke it through the interface. Conversely, if an architectural rule forbids `ViewLayer` from calling `Repository.save()` directly, `declare error` can fail the build as soon as the code contains the invalid call, without needing to execute that branch.

**Lesson objectives:** understand the syntax and semantics of inter-type fields/methods/constructors, `declare parents`, `declare error`, and `declare warning`; know access/type limitations; organize clear, testable build rules; and distinguish build-time guarantees from runtime checks.

## 2. Review of Related AspectJ Concepts

- **Aspect:** unit containing pointcuts, advice, and static cross-cutting declarations.
- **Join point:** a point recognized by the AOP model, such as calling or executing a method.
- **Pointcut:** expression selecting a set of join points, used for advice or check declarations.
- **Advice:** code executed when a selected join point occurs.
- **Inter-type declaration:** a declaration inside an aspect adding members or structure to another type.
- **Weaving:** step merging aspects with related classes, occurring at compile time, post-compile, or load time depending on mechanism.
- **Build-time architecture rule:** a constraint checked at compile/weave time over join points analyzable by the compiler.

For instance:

~~~aspectj
before(): execution(* Shipment.process(..)) {
    System.out.println("before process");
}
~~~

This is an **illustrative aspect fragment**, assuming type `Shipment` has method `process`. It represents dynamic crosscutting: before each matching execution join point, advice runs.

By contrast:

~~~aspectj
public String Shipment.describe() {
    return "Shipment";
}
~~~

This is an **inter-type method**, not advice. It declares an added method on `Shipment` in the woven program. To be complete, it must sit inside an aspect with class `Shipment` available. Complete runnable examples appear later.

## 3. What Structure Do Inter-Type Declarations Change?

### 3.1. Adding a Method to Another Type

General syntax:

~~~aspectj
[modifiers] ReturnType TargetType.methodName(Parameters) {
    // method body
}
~~~

Example:

~~~aspectj
public String Shipment.describe() {
    return "Shipment:" + id();
}
~~~

This is a snippet depending on class `Shipment` having method `id()`. After weaving, `Shipment` has a `describe()` method usable per visibility rules. The keyword **`this`** inside an inter-type method body refers to the `Shipment` instance receiving the call, **not** the aspect instance.

If an introduced method matches the signature of an existing member or conflicts with other introduced members, the compiler/weaver may report an error. Do not treat ITDs as a mechanism to arbitrarily override any existing method.

### 3.2. Adding a Field

Syntax:

~~~aspectj
[modifiers] FieldType TargetType.fieldName = initialValue;
~~~

Example:

~~~aspectj
private int Shipment.readCounter = 0;
~~~

A new instance field is introduced onto every woven `Shipment` instance. In AspectJ, this `private` inter-type member is scoped to the **declaring aspect**, meaning code in the aspect is allowed to access it. The field does not become a global variable shared across all `Shipment` objects merely because it was declared inside an aspect.

However, adding state can affect memory, thread safety, serialization, initialization order, and class invariants. For types shared across threads, a counter incremented with `++` is not automatically safe under contention. Consider `AtomicInteger` or a dedicated design if concurrent metrics are needed.

### 3.3. Adding a Constructor

Syntax:

~~~aspectj
[modifiers] TargetType.new(Parameters) {
    // initialization
}
~~~

**Illustrative-only** example:

~~~aspectj
public Tag.new(String text) {
    this.text = text;
}
~~~

This snippet assumes `Tag` is a class with an assignable `text` field and no conflicting constructor. AspectJ does not allow declaring inter-type constructors for interfaces. An introduced constructor cannot be used to assign `final` fields declared inside the target type itself; therefore review initialization invariants rather than using ITDs to construct objects arbitrarily.

Also watch zero-argument constructors: a class declaring no constructors may already have an implicit default no-arg constructor generated by Java. Adding a zero-arg inter-type constructor can conflict even though the source file shows no explicit constructor line.

### 3.4. Changing Type Relationships with `declare parents`

Key forms:

~~~aspectj
declare parents: TargetTypePattern implements InterfaceType;
declare parents: TargetTypePattern extends SuperclassType;
~~~

**`implements`** makes a type or group of types additionally implement an interface. **`extends`** modifies superclass relationships within valid Java/AspectJ type-system rules and limits; it cannot arbitrarily break inheritance invariants or give a Java class multiple superclasses.

Example:

~~~aspectj
declare parents: Shipment implements Described;
public String Shipment.describe() {
    return "shipment:" + id();
}
~~~

After weaving, `Shipment` satisfies the `Described` contract. If `declare parents` adds an interface with abstract methods not yet fulfilled by the class or an ITD, the compiler/weaver may report an error. Type, access, and compatibility rules must still be met; `declare parents` is not an arbitrary runtime cast.

## 4. Standalone Runnable Example: Adding Interface, Field, and Method

The example below uses **code-style AspectJ**, consisting of one plain Java file and one `.aj` file. The Java class knows nothing about the added interface in its own source, yet after compile-time weaving it can be used as a `Described`.

### File `IntroDemo.java`

~~~java
class Shipment {
    private final String code;

    Shipment(String code) {
        this.code = code;
    }

    String code() {
        return code;
    }
}

interface Described {
    String describe();
}

public class IntroDemo {
    public static void main(String[] args) {
        Shipment shipment = new Shipment("S-7");
        Described described = shipment;
        System.out.println(described.describe());
        System.out.println("reads=" + shipment.readCount());
    }
}
~~~

### File `ShipmentIntroduction.aj`

~~~aspectj
public aspect ShipmentIntroduction {
    declare parents: Shipment implements Described;

    private int Shipment.readCounter = 0;

    public String Shipment.describe() {
        this.readCounter++;
        return "Shipment:" + this.code();
    }

    public int Shipment.readCount() {
        return this.readCounter;
    }
}
~~~

### Compile and Run

Requires JDK 17+ and the **AspectJ `ajc`** toolset supporting Java 17 sources. Also requires the AspectJ runtime library (`aspectjrt.jar`) from a compatible distribution. Place `IntroDemo.java`, `ShipmentIntroduction.aj`, and `aspectjrt.jar` in the same directory.

On Linux/macOS:

~~~bash
mkdir -p out
ajc -17 -classpath aspectjrt.jar -d out IntroDemo.java ShipmentIntroduction.aj
java -cp out:aspectjrt.jar IntroDemo
~~~

On Windows PowerShell:

~~~powershell
mkdir out
ajc -17 -classpath aspectjrt.jar -d out IntroDemo.java ShipmentIntroduction.aj
java -cp "out;aspectjrt.jar" IntroDemo
~~~

**Expected program output upon successful weaving:**

~~~text
Shipment:S-7
reads=1
~~~

Explanation:

1. The original Java file declares only `Shipment`, `Described`, and `IntroDemo`, without declaring `implements` or `describe()` on `Shipment`.
2. The aspect adds interface `Described` to `Shipment` via `declare parents`, then adds the `describe()` implementation.
3. Field `readCounter` is introduced individually onto each `Shipment` instance; each call to `describe()` increments the counter by one. `readCount()` returns the call count.
4. Because compile-time weaving processes both `.java` and `.aj`, the compiler can type-check the assignment `Described described = shipment` and the call `shipment.readCount()`.
5. If `javac` is run on the original Java file alone without including the aspect in the build, these two references fail to compile: plain Java does not yet know `Shipment` is `Described` and does not have `readCount()`.

**Verification limitation:** the authoring environment lacks the `ajc` command, so the example and stdout are presented as expected output according to AspectJ semantics, without claiming actual local compilation/weaving was executed here. When running the exercise, use `ajc -version` to confirm the compiler and inspect terminal errors before evaluating output.

### Why Is This Static Crosscutting?

No pointcut watches when `describe()` is called in order to *create* the method. The method and interface already exist in the type structure after weaving. A reader opening only `Shipment.java` will not see `readCount()` or `implements Described`; understanding the actual type requires reading both `ShipmentIntroduction.aj` and the weave configuration.

This is both the benefit of extending behavior without editing the original class and a cost that must be managed in module design.

## 5. Limitations of Inter-Type Declarations

### 5.1. Target Types Must Belong to the Woven Code Set

An aspect declaring an added member for a type does not mean every existing compiled class/copy automatically gets modified. The compiler or weaver must genuinely receive and process the target's bytecode/source. If another module loads an unwoven copy of `Shipment`, it will not have the `Described` contract added in the same way.

This matters when modules are built separately, packaged as separate libraries, or loaded by different class loaders. When an inter-type interface affects implementations, the interface and top-level implementation classes must remain consistent with the woven build to prevent runtime missing-member errors.

### 5.2. Visibility Is Not Identical to Writing Directly in Class Source

ITD members can be declared `public`, `private`, or default-package per AspectJ rules. For a `private` member, access scope belongs to the declaring aspect; do not confuse it with a `private` member appearing directly inside the target's Java source. AspectJ does not support `protected` inter-type members with the usual syntax.

Depending on design, a `public` introduced method becomes part of the woven type's API and can cause clients to depend on the aspect. Removing the aspect makes that API contract disappear. Therefore, core public APIs should generally be declared directly in the owning module rather than introduced by an optional aspect.

### 5.3. Member Collisions, Inheritance, and Metadata

If two aspects introduce the same `public` member or one colliding with the target class, ambiguity/conflict errors can occur. For `declare parents`, Java supports only single inheritance for classes; superclass/interface relationships must remain valid. Adding an interface may also introduce obligations to implement methods.

Adding stateful fields creates initialization and thread-safety responsibilities. Serialized data from woven classes can differ from unwoven classes. Such changes must be managed like type/API changes, with compatibility testing.

### 5.4. Do Not Use ITDs to Hide Major Domain Changes

A utility introduced method like `describe()` can reduce boilerplate. However, introducing core business operations such as `calculateBalance()`, `transferOwnership()`, or `commitPayment()` from outside the domain module scatters invariants. Maintainers struggle to see where critical logic lives and who owns it.

Consider before using ITDs:

- Who owns the contract the new member implements?
- Would changing or removing the aspect break a module's API?
- Must clients know about the woven type just to compile?
- Would an adapter/decorator or explicitly declared interface be clearer?
- Does accessing the type's state create coupling to internal implementation?

ITDs fit when structural change is genuinely a static cross-cutting policy, the target set is controlled, and weaving is a mandatory part of the build.

## 6. Checking Architectural Rules at Build Time

AspectJ provides two declarations:

~~~aspectj
declare warning: PointcutExpression : "message";
declare error: PointcutExpression : "message";
~~~

They instruct the compiler/weaver to emit a warning or error whenever a **potentially reachable join point** matches the pointcut. Rather than waiting until runtime, the build can detect an illegal dependency path in code.

Policy example: the UI layer may only call the use-case layer; it must not call `Repository.save()` directly. If a call site from `ViewLayer` to `Repository.save()` appears in woven code, `declare error` fails the build.

### Key Points About Check Timing

- **`declare warning`**: reports a violation for review; build policy can decide whether warnings fail the pipeline.
- **`declare error`**: reports a compile/weave error for selected join points; the build must be treated as invalid.
- Pointcuts checked at this stage must rely on statically determinable factors such as kinded/scoping pointcuts: `call(...)`, `execution(...)`, `within(...)`, `withincode(...)`.
- You cannot ask `declare error`/`warning` to decide based on purely runtime factors such as `cflow`, `cflowbelow`, `this`, `target`, `args`, or `if`. Those conditions are known only when the program runs and are unsuitable as compile-time checks.
- These checks cover only join points **present in code seen by the compiler/weaver** and selectable by the pointcut. They do not automatically inspect modules outside weaving scope or arbitrary dynamic/reflective calls.

This is a **structural constraint**, not a replacement for business testing, runtime access control, or comprehensive security analysis.

## 7. `declare error` Rule Example: Preventing Architectural Layer Bypass

Assume a system has three types: `Repository`, `UseCase`, and `ViewLayer`. `ViewLayer` calls only `UseCase`; `UseCase` calls `Repository`.

### File `BoundaryDemo.java`

~~~java
class Repository {
    void save(String value) {
        System.out.println("stored:" + value);
    }
}

class UseCase {
    private final Repository repository;

    UseCase(Repository repository) {
        this.repository = repository;
    }

    void execute(String value) {
        repository.save(value);
    }
}

class ViewLayer {
    private final UseCase useCase;

    ViewLayer(UseCase useCase) {
        this.useCase = useCase;
    }

    void submit(String value) {
        useCase.execute(value);
    }
}

public class BoundaryDemo {
    public static void main(String[] args) {
        Repository repository = new Repository();
        UseCase useCase = new UseCase(repository);
        ViewLayer view = new ViewLayer(useCase);
        view.submit("OK");
    }
}
~~~

### File `ArchitectureRules.aj`

~~~aspectj
public aspect ArchitectureRules {
    declare error:
        call(* Repository.save(..)) && within(ViewLayer)
        : "ViewLayer must call UseCase, not Repository.save";

    declare warning:
        call(* Repository.save(..)) && within(BoundaryDemo)
        : "Move persistence calls into UseCase";
}
~~~

Explanation of the expressions:

- **`call(* Repository.save(..))`** selects call sites to any method `save` with any matching parameter list on type `Repository`, with any return type.
- **`within(ViewLayer)`** requires the call site to be declared inside `ViewLayer`'s code.
- **`&&`** requires both conditions to hold together.
- Because valid code calls `repository.save()` only from `UseCase.execute()`, the forbidden rule on `ViewLayer` **does not match**.
- The second `declare warning` shows how to express a warning, yet in the valid code `BoundaryDemo` does not call `Repository.save()` directly, so it also does not match.

### Compiling the Valid Version

~~~bash
mkdir -p out
ajc -17 -classpath aspectjrt.jar -d out BoundaryDemo.java ArchitectureRules.aj
java -cp out:aspectjrt.jar BoundaryDemo
~~~

**Expected program stdout:**

~~~text
stored:OK
~~~

To demonstrate rule violation, replace the body of `ViewLayer.submit()` with the following snippet and recompile:

~~~java
void submit(String value) {
    Repository bypass = new Repository();
    bypass.save(value);
}
~~~

This is an **illustrative replacement snippet**, not a complete file. When the compiler/weaver sees the `Repository.save()` call inside `ViewLayer`, the call site matches both parts of `declare error`. The build must fail with the declared message:

~~~text
ViewLayer must call UseCase, not Repository.save
~~~

**Do not assert the entire console output matches a single exact line:** error message formatting, file/line info, warnings, and exit codes depend on the `ajc` version/configuration. The line above is the **declared message portion**, not a verbatim transcript of an executed compiler session.

Notable point: even if `submit()` is never executed at runtime, a **violating call merely existing in woven code** suffices for `declare error` to detect it. The check does not evaluate whether `value` equals `"OK"`; it evaluates the structural dependency location.

## 8. Writing Accurate and Maintainable Architectural Pointcuts

### 8.1. Choose `call` Rather Than `execution` to Inspect Callers

If the question is "does module A **call** module B's API?", pointcuts typically combine **`call(...)`** with **`within(...)`** or **`withincode(...)`** to identify the **caller side**.

~~~aspectj
declare error:
    call(* data.Repository+.save(..))
    && within(ui..*)
    : "UI must not call storage directly";
~~~

This is an **illustrative syntax fragment** with hypothetical packages/types `data.Repository` and `ui..*`. The **`+`** after a type pattern includes corresponding subtypes; check the pattern against the actual signature of the call join point. Do not use `execution(* Repository.save(..))` alone to infer who called it; `execution` selects the method body, not the dependency path from UI.

If you want to forbid a method inside module B itself from being executed, `execution` and `within` may fit better. First identify **which kind of violation you want to detect**.

### 8.2. Restrict by Module/Package

A rule targeting the entire project might catch tests, admin tools, or packages allowed legitimate exceptions. Use `within(module..*)` or explicitly named types to describe exact scope. Where valid exceptions exist, express them explicitly—for example, excluding a bootstrap package responsible for wiring modules. Yet overly broad exceptions strip the rule of value.

Renaming packages, moving classes, or switching from direct calls to reflection can change the matched set without changing the code's intent. Therefore every rule needs positive and negative tests: a valid pattern is accepted, and an invalid pattern is caught.

### 8.3. Rules Should Not Depend on Runtime State

For instance, wanting to forbid "users without the ADMIN role from calling `save()`" is a **runtime authorization check**; `declare error` cannot decide based on the logged-in user's role. Similarly, whether a call handles bad data, writes duplicate DB rows, or exceeds a quota is a runtime/domain question.

You can use `declare error` to forbid **structural access** directly to a persistence API, while policy and business data must still be checked at an appropriate execution boundary.

## 9. Frequently Overlooked Points When Using ITDs and `declare` Rules

### 9.1. Understanding Behavior from Source Code

Opening `Shipment.java` alone does not show the new interface/method; opening `ViewLayer.java` alone does not show that the build is blocked by `ArchitectureRules`. Full understanding requires also reading the aspects and the build configuration defining the weave set.

Keep a **static declaration map** in an easy-to-find place:

| Target / Code Region | Applied Aspect | Change or Rule | Verification Evidence Needed |
| --- | --- | --- | --- |
| `Shipment` | `ShipmentIntroduction` | Implements `Described`, `describe()`, `readCounter`, `readCount()` | After weaving, type/methods exist and behave right |
| `ViewLayer -> Repository` | `ArchitectureRules` | `declare error` on direct `save` call | Invalid sample fails compilation |
| `EntryPoint -> Repository` | `ArchitectureRules` or similar rule | May warn on call paths needing review | Both valid and violating samples tested |
| Type hierarchy | `declare parents` | Adds valid superinterface/superclass | No type or API conflicts |

The table is an illustrative template; real projects must record exact type names, weaving scope, and activation conditions.

### 9.2. Compile-Time Weaving vs. Load-Time Weaving

Inter-type declarations and `declare` checks require the compiler or weaver to actually see the relevant types/join points. With **compile-time weaving**, many violations are caught during the build, fitting the goal of blocking architecturally invalid pull requests. With **load-time weaving**, some detections may happen only when classes load; do not claim all violations were proven at build time if weaving occurs only at runtime.

If the requirement is "a green build means no forbidden calls exist," ensure rules and the entire relevant class set participate in the build-time check, rather than just shipping an aspect JAR and waiting for runtime.

### 9.3. Paths Outside Weaving Scope

The compiler cannot conclude everything about unwoven code, dynamically generated classes, native calls, reflection, or services running elsewhere. A cross-module dependency policy may also need module dependency rules, code reviews, or appropriate static analysis. Never treat `declare error` as an absolute security guarantee.

### 9.4. Conflicts with the Java Type System

ITDs adding APIs must be valid in Java: parameter/return types, visibility, interface contracts, field/method conflicts, inheritance, and initialization. The compiler provides early feedback, yet behavioral and binary compatibility tests are still needed. Under JPMS, `exports`/`opens` and class loading also affect integration scope; do not open private packages indiscriminately just for convenient weaving.

### 9.5. Using Warnings Purposefully

Warnings suit migrating a legacy architecture, tracking soon-to-be-deprecated APIs, or flagging undesired call paths that cannot all be fixed immediately. Errors suit agreed architectural invariants. Each rule needs an owner, clear remediation guidance, controlled exceptions, and promotion from warning to error once ready.

## 10. Designing and Testing Constraints

A practical workflow:

1. **Define the contract:** which types need new members/interfaces? Which module boundaries must not be crossed?
2. **Write rules in structural language:** type relationships for `declare parents`; specific call/definition points for `declare error`/`warning`.
3. **Wire the build properly:** compile/weave both the code whose types change and the code to check; inspect compiler messages.
4. **Test valid samples:** woven classes can call ITD members, and valid flows are not falsely flagged by `declare error`.
5. **Test invalid samples:** create a forbidden direct call and verify the build fails; keep invalid samples out of main application sources.
6. **Verify API:** introduced members have stable visibility/types and do not collide with existing code.
7. **Test runtime:** real functionality works properly; aspects introduce no dangerous state or initialization bugs.
8. **Automate:** put the weave/rule-check step into build/CI; when new modules are added, verify whether they are covered.
9. **Audit refactors:** could package renames, type renames, or dependency changes break pattern matching or catch unwanted types?
10. **Document:** record owner, scope, error message, and how to fix violations.

For every `declare error`, maintain a dedicated **negative compilation** test: invalid source must be rejected by the compiler. A test that runs only when compilation succeeds does not prove the rule blocks violations. Conversely, if the compiler fails due to invalid Java syntax rather than `declare error`, the test is also invalid; match against the expected message.

## 11. Distinguishing Build Checks from Runtime Policies

| Need | Suitable Tool / Scope | Why |
| --- | --- | --- |
| Add method/interface to a woven type | Inter-type declaration, `declare parents` | Alters static type structure |
| Forbid UI from calling Repository directly | `declare error` on `call` + `within` | Call site can be identified at build time |
| Warn on legacy API still being called | `declare warning` | Prompts gradual refactoring |
| Check logged-in user's permission | Runtime authorization/advice at trusted boundary | Principal/permissions vary at runtime |
| Measure duration of a call | Advice + monotonic clock | Duration exists only during execution |
| Decide whether an order is valid | Domain logic | Depends on business data/state |
| Verify all modules obey dependency direction | AspectJ rules if join points are covered; add dependency/static checks as needed | Not every dependency is a method-call join point |
| Ensure code never leaks data on any branch | Security testing, policies, and other controls | `declare error` does not analyze full runtime state |

Do not use ITDs to add "business success" to a type without defining owner and contract. Do not use `declare error` to infer that a specific user is authorized to update a specific record. Static techniques excel at describing **structure**, while runtime requirements need corresponding runtime checks.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking ITD is advice running on every call | Misunderstands when methods/fields appear | Distinguish static type changes from dynamic advice execution |
| Using plain `javac` for programs with `.aj` | Compiler lacks syntax/weave results | Use `ajc` or an equivalent weaving step |
| Weaving only aspect, not target | Target type lacks new members | Include targets in weaving scope |
| Introducing a method with a colliding signature | Member error or ambiguity | Inspect API and other aspects |
| Adding zero-arg constructor colliding with default | Constructor conflict | Account for Java's implicit default constructor |
| Assigning target's `final` field from introduced constructor | Invalid | Initialize in owner or use another design |
| Treating `private` ITD like `private` in target source | Misunderstands access scope | Read visibility relative to declaring aspect |
| Using `target`/`args`/`cflow` in `declare error` | Cannot be decided purely at build time | Choose static PCDs: `call`/`execution`/`within`... |
| Using `execution` to detect "UI calling DB" | Does not identify caller source | Use `call` combined with `within` on UI side |
| Running rules only at load time while claiming build blocks | Violations may appear only when run | Configure compile-time weaving/checks in CI |
| Rule matches too broadly | False positives, needless build failures | Narrow types/packages and test exceptions |
| Lacking violation tests | Rule may silently stop matching after refactor | Negative compilation test |
| Introducing unsynchronized state | Races on field across threads | Address thread safety of new members |
| Changing public API via optional aspect | Clients depend on members that can vanish | Treat ITD as mandatory or declare API directly |

## 13. Self-Assessment Exercises

**Exercise 1.** A legacy class `Report` needs to implement interface `Identifiable` and provide method `id()`. Explain how to use `declare parents` and an inter-type method; if `Report` already has an incompatible `id()` method, what can happen?

**Exercise 2.** A counter field is introduced as `private int Report.counter = 0`. Does that field belong to each `Report` object or is it shared aspect state? When multiple threads increment `counter`, what must be considered?

**Exercise 3.** Why can `declare error: call(* Repository.save(..)) && within(ViewLayer)` block violations before runtime, whereas the condition "caller has role ADMIN" cannot be decided the same way at build time?

**Exercise 4.** A build uses only `javac` on `IntroDemo.java` without weaving `ShipmentIntroduction.aj`. Predict what kind of errors will occur, and why?

**Exercise 5.** A third-party library is not passed to the compiler/weaver yet contains a violating call path. Does a clean build suffice to prove the system-wide architectural rule is met? State what step must be added.

**Guided answers:** (1) `declare parents: Report implements Identifiable` and a contract-compatible ITD method; conflicting members cause an error. (2) Instance field per `Report` object; `++` is not automatically concurrency-safe. (3) The `call`/`within` rule is static structure, while user role is runtime data. (4) Plain Java does not know the introduced members and relationships, so those references fail to compile. (5) No; expand weaving/check scope or add an appropriate dependency-analysis tool.

## 14. Takeaways

- **Inter-type declarations** alter type structure: methods, fields, constructors, and inheritance/interface relationships.
- **`declare parents`** expresses adding `extends`/`implements` while remaining subject to type-system constraints.
- **`declare error`/`warning`** express static join point rules for the compiler/weaver to warn on or block.
- For **caller -> receiver** boundaries, consider **`call(...) && within(...)`** before choosing `execution(...)`.
- Runtime-dependent conditions such as **`this`, `target`, `args`, `cflow`, `if`** are unsuitable as filters for `declare error`/`warning`.
- Effectiveness depends on **which classes are actually woven** and when weaving occurs; a build rule is only as strong as its inspection scope.
- Every API change via ITD and every build rule needs an owner, positive/negative tests, and documentation.

**Conclusion:** AspectJ can organize not only cross-cutting runtime behavior but also type structure and architectural rules at build time. Use ITDs when a clearly governed structural change is needed, and use `declare error`/`warning` to turn statically determinable dependency boundaries into compiler feedback. Combined with testing and complete weaving scope, programs become easier to maintain and architectural violations are caught early.
