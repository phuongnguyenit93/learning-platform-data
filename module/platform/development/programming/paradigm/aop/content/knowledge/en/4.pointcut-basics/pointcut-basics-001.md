# Selecting Points by Type, Method Name, and Method Signature

In **Aspect-Oriented Programming (AOP)**, a **pointcut** is a rule that selects the **join points** (points of interception) where advice is applied. A foundational approach is filtering method-related points based on three factors: **owning type**, **method name**, and **method signature**.

For example, a policy to "write an audit log when saving a document" might select specifically the method `DocumentOperations.save(String)`. It must exclude `DocumentOperations.save(int)`, `DocumentOperations.find(String)`, and `CustomerOperations.save(String)`, even though those methods share part of the name, type, or parameters.

**Core idea:** a pointcut must select exactly the points where cross-cutting behavior is needed, without unintentionally covering other points. This directly affects the correctness of auditing, logging, metrics, access control, and other AOP policies.

> This article describes the **general** AOP model. The patterns `type=...`, `name=...`, and `parameters=...` are **conceptual notation only**, not a unified or executable pointcut syntax for a specific library. The ability to select a kind of join point also depends on the weaving/interception technique.

## 1. Where Does a Pointcut Stand in the AOP Model?

A **join point** is an execution event or location where an AOP mechanism can intercept. For methods, the kinds commonly modeled are **method call** (the site where the call is issued) and **method execution** (the boundary where the target method starts running). Not every tool supports both.

A **pointcut** is the criterion for selecting join points. **Advice** is the processing logic that runs before, after, on error, or around the selected points. An **aspect** typically packages a pointcut together with advice to serve a cross-cutting concern.

```text
Available interception points
    |
    |-- DocumentOperations.save(String)
    |-- DocumentOperations.save(int)
    |-- DocumentOperations.find(String)
    |-- CustomerOperations.save(String)
    |-- CustomerOperations.find(String)
    |
    v
Pointcut:
    type       = DocumentOperations
    name       = save
    parameters = [String]
    |
    v
Selects only DocumentOperations.save(String)
    |
    v
Advice is applied when the corresponding join point actually occurs
```

If a method satisfies the metadata rules but is invoked through a path that the tool cannot observe, the advice still might not run. **A correct matcher** and **proper weaving/interception coverage** are two separate conditions.

### Static Sites vs. Dynamic Execution Count

A method can be called multiple times from multiple places; a call site inside a loop can also generate many invocations. If a pointcut matches and the mechanism supports all of those invocations, the advice can run many times. You must not infer from "one method is selected" that "advice only runs once."

## 2. Three Filter Conditions and Intersection

| Condition | Question | Example |
| --- | --- | --- |
| **Type** | Which API/implementation does the method belong to? | `DocumentOperations` |
| **Name** | What operation name does the method perform? | `save` |
| **Signature** | Do the name and parameter type list match? | `save(String)` |
| **Combined** | Are all three conditions true together? | `DocumentOperations.save(String)` |

A filter can be described in pseudocode:

```text
matches(joinPoint) =
    typeMatches(joinPoint)
    AND nameMatches(joinPoint)
    AND signatureMatches(joinPoint)
```

When the type condition is true but the name is wrong, or the name is right but the parameters are wrong, the result must be **not selected**. Combining conditions with AND narrows the scope; OR widens the scope; NOT excludes an unwanted set. If the tool supports compound expressions, parentheses are needed to express the intended grouping accurately.

**Do not confuse using reflection to find `Method` objects with matching metadata with full AOP.** AOP also has to combine advice into the join point within the execution flow.

## 3. Filtering by Type

This is the boundary that prevents mistakenly selecting two methods with the same name and parameters in two unrelated components.

```java
// Illustrative declarations, not a standalone runnable program.
interface DocumentOperations {
    void save(String documentId);
}

interface CustomerOperations {
    void save(String customerId);
}
```

Both interfaces have `save(String)`. If you care about auditing document saves, filtering by **type = DocumentOperations** excludes the method on `CustomerOperations`.

### 3.1. "Type" Can Carry Different Meanings

You must determine which kind of type your mechanism evaluates:

- **Declaring type:** the type that actually declares the method. In Java reflection, `Method.getDeclaringClass()` tells you this.
- **Static receiver type:** the type that caller code knows at compile time (for example, a variable declared as an interface).
- **Runtime receiver/target type:** the class of the actual object receiving the call.
- **Type hierarchy:** an exact type, subtypes, classes implementing an interface, or a set of types in a package.

Example:

```java
DocumentOperations operations = new FileDocumentService();
operations.save("D-1");
```

This is illustrative code, assuming `FileDocumentService` implements the interface. The call is written through the static type `DocumentOperations`, but the method that actually runs can reside in `FileDocumentService`.

A pointcut selecting **call** on the caller side may rely on the static method information of the call; a pointcut selecting **execution** may care about the executing implementation. Do not assume "type" means runtime class in every pointcut language.

### 3.2. Inheritance Causes Declaring Type to Differ from Runtime Type

```java
class BaseDocumentService {
    public void save(String id) { }
}

class CachedDocumentService extends BaseDocumentService {
    // Does not override: inherits save(String).
}
```

The method `save(String)` is **declared in `BaseDocumentService`** even though it can be called on an instance of `CachedDocumentService`. `getDeclaredMethods()` on the subclass does not include inherited methods; `getMethods()` can find inherited public methods.

Therefore, "declaring type is exactly the subclass" and "target is a subtype of the base class" are two different rules. Choose the type according to the contract you truly need to cover, and test both inherited and overridden method cases.

### 3.3. Package and Subtype Are Not Synonymous

"Belonging to package `com.example.billing`" does not mean "being a subtype of `BillingOperations`." A package is a naming organization location; a subtype is a type relationship. Some DSLs distinguish a wildcard for an exact single package from a pattern that includes subpackages. Verify the syntax of the tool you are using.

A pointcut that selects types by a stable interface usually expresses intent more clearly than just matching classes whose names contain `Service`, though an interface alone does not guarantee that every implementation will be covered by every interception technique.

## 4. Filtering by Method Name

A name is an easy-to-read signal, but it does not fully describe behavior.

### 4.1. Exact Match

`name = "save"` means the name must be exactly `save`. It does not automatically match `saveAll` or `resave`. However, it can select multiple `save(...)` overloads and multiple types with the same method name.

### 4.2. Pattern Matching

Possible targets include:

```text
name exactly "find"                   -> find
name starts with "find"              -> find, findAll, findById
name ends with "Async"               -> loadAsync, publishAsync
name in {"create", "update", "delete"} -> an explicit set of names
```

These are **intent descriptions**, not pointcut expressions that can be executed verbatim. Glob-style wildcards, regular expressions, and an AOP engine's notation can differ. In Java, regex uses different rules from globs—for example, `.*` rather than simply `*` to represent an arbitrary string.

### 4.3. Name Is a Dependency That Must Be Tested on Refactor

If a pointcut selects `save*`, it might accidentally select a newly added `saveTemporary`. If `save` is renamed to `persist`, it can stop matching even though the business behavior has not changed. You need to test both methods that *must match* and those that *must not match* when renaming, adding overloads, or moving types.

## 5. What Does a Method Signature in Java Consist Of?

By the definition of the Java language, a **method signature** is tied to the **method name** and the **list of parameter types** according to language rules (accounting for type/generic erasure or adjustment as appropriate). **Return type, modifiers, and the `throws` list are not part of a Java signature.**

An **AOP selection pattern** may still support additional constraints on return type, visibility, static/instance, annotations, or declaring type. Those constraints should not be mislabeled as "components of a Java signature."

### 5.1. Overloading: Same Name, Different Parameters

```java
// Illustrative declaration code.
class DocumentStore {
    void save(String id) { }
    void save(int id) { }
    void save(String id, boolean overwrite) { }
}
```

| Method | Number/Order of Parameter Types | Matches `save(String)`? |
| --- | --- | --- |
| `save(String)` | One `String` | Yes |
| `save(int)` | One `int` | No |
| `save(String, boolean)` | `String` then `boolean` | No |

A pattern that only constrains the name `save` will be much broader. A parameter pattern for "exactly one String" differs from a pattern for "String first, possibly followed by other parameters."

### 5.2. Parameter Order Matters

```java
void transfer(String account, long amount);
void transfer(long amount, String account);
```

The two methods above have different signatures because the order of parameter types differs. If a matcher checks only for the same *set* of types and ignores order, it may select the wrong one. When using reflection, compare `Class<?>[]` in order, such as with `Arrays.equals(...)`.

### 5.3. Primitives and Wrappers Differ

```java
void setLimit(int max);
void setLimit(Integer max);
```

`int.class` and `Integer.class` are two distinct types in reflection. Java performs boxing/unboxing at the call site, but a signature matcher based on parameter type does not automatically treat them as equivalent. If you want to select both, express an explicit OR.

### 5.4. Arrays and Varargs

```java
// Two separate illustrative variants; do not place both simultaneously
// in the same class as two independent overloads.
void publish(String[] ids);
void publish(String... ids);
```

Both carry a `String[]` parameter at the JVM level. You cannot overload solely by replacing array syntax with varargs because they have the same signature form. Reflection's `getParameterTypes()` returns `String[].class` in both cases; `isVarArgs()` can help check whether a method was declared using varargs.

### 5.5. Return Type and `throws` Are *Additional* Conditions

```java
// Illustrative declaration, not a standalone runnable file.
public String find(String id) throws java.io.IOException;
```

- **Java Signature:** `find(String)`.
- **Return type:** `String`; can be another filter condition.
- **Visibility:** `public`; can be another filter condition.
- **Declared exception:** `IOException`; does not create a distinct signature and does not cover all runtime errors.

You cannot create two Java overloads with the same name and parameters that **differ only in return type** within the same class. Thus, a pointcut with a return-type condition is *filtering further*, not distinguishing a newly valid overload.

## 6. Runnable Java 17+ Example: Selecting Exactly One Overload

This example builds a matcher from **type + name + parameter types**, adding **return type** as a secondary filter. It uses `java.lang.reflect.Proxy` in Java SE to run a "before advice" when a call passes through the proxy on a matching method.

This is an example of **conditional interception**, not an AOP tool supporting every join point or a standard pointcut syntax. It demonstrates both how matching works and the limitation when a call bypasses the proxy.

Save the file **`PointcutSelectionDemo.java`** in UTF-8:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public class PointcutSelectionDemo {
    interface DocumentOperations {
        void save(String id);
        void save(int id);
        String find(String id);
    }

    static final class DocumentService implements DocumentOperations {
        @Override
        public void save(String id) {
            System.out.println("business.save(String): " + id);
        }

        @Override
        public void save(int id) {
            System.out.println("business.save(int): " + id);
        }

        @Override
        public String find(String id) {
            System.out.println("business.find(String): " + id);
            return "found:" + id;
        }
    }

    static boolean matches(Method method) {
        boolean typeMatches =
                method.getDeclaringClass() == DocumentOperations.class;
        boolean nameMatches = method.getName().equals("save");
        boolean parameterMatches = Arrays.equals(
                method.getParameterTypes(),
                new Class<?>[] { String.class });

        // Return type is an additional condition, outside the Java signature.
        boolean returnMatches = method.getReturnType() == void.class;

        return typeMatches && nameMatches
                && parameterMatches && returnMatches;
    }

    static DocumentOperations withAdvice(DocumentOperations target) {
        return (DocumentOperations) Proxy.newProxyInstance(
                DocumentOperations.class.getClassLoader(),
                new Class<?>[] { DocumentOperations.class },
                (proxy, method, arguments) -> {
                    if (matches(method)) {
                        System.out.println(
                                "[advice] " + method.getName() + "(String)");
                    }
                    try {
                        return method.invoke(target, arguments);
                    } catch (InvocationTargetException error) {
                        throw error.getCause();
                    }
                });
    }

    public static void main(String[] args) {
        DocumentOperations target = new DocumentService();
        DocumentOperations service = withAdvice(target);

        service.save("DOC-7");
        service.save(42);
        System.out.println(service.find("DOC-7"));

        // Direct call: bypasses the proxy.
        target.save("DIRECT");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 PointcutSelectionDemo.java
java PointcutSelectionDemo
```

**Exact standard output:**

```text
[advice] save(String)
business.save(String): DOC-7
business.save(int): 42
business.find(String): DOC-7
found:DOC-7
business.save(String): DIRECT
```

### 6.1. Why Does Only the First Line Have Advice?

`service.save("DOC-7")` calls the `save(String)` overload on the interface proxy, satisfying type, name, params, and return. The handler prints the `[advice]` line before `method.invoke(...)` forwards to the target.

`service.save(42)` has a declared parameter of `int`, so it fails `parameterMatches`. `service.find("DOC-7")` fails `nameMatches`. `target.save("DIRECT")` matches the signature in terms of metadata, but **goes directly to the target**, bypassing the handler. This proves that defining a correct filter does not guarantee that every call path is intercepted.

### 6.2. Role of Each Reflection API

- `Method.getDeclaringClass()`: identifies the type **declaring the method**. In the example, the `Method` object is received by the handler from the interface proxy; it should not be interpreted as the runtime class of the target.
- `Method.getName()`: retrieves the method name, without parameter count/type information.
- `Method.getParameterTypes()`: retrieves the ordered list of parameter `Class<?>` objects after erasure.
- `Method.getReturnType()`: retrieves the return type, used as an additional filter.
- `Method.invoke(target, arguments)`: invokes the method on the target, and may wrap exceptions thrown by the target in `InvocationTargetException`; the `catch` block unwraps it to preserve the original error.

The example selects exactly one overload and has deterministic output, making it easy to verify. It does not demonstrate interception of private/static methods, bytecode weaving, or internal self-calls.

## 7. Wildcards and Selecting a Family of Methods

You do not always want to select a single exact method. A timing policy might want to select all query methods within the same API.

| Goal | Conceptual Notation | Scope |
| --- | --- | --- |
| One overload | `type=DocumentOperations; name=save; params=[String]` | Only one signature |
| All overloads with the same name | `type=DocumentOperations; name=save; params=ANY` | Every `save(...)` |
| A name family | `type=DocumentOperations; name startsWith save` | `save`, `saveAll`,... |
| All methods of a type | `type=DocumentOperations; name=ANY; params=ANY` | Very broad scope |
| Multiple types | `type in [DocumentOperations, ArchiveOperations]` | Two API groups |

This is **illustrative notation**, not expressions that can be copied into every AOP engine. Wildcard syntaxes can differ regarding package dots, subtypes, parameter counts, or return-type patterns.

### 7.1. No Parameters Differs from Any Parameters

- `params=[]`: strictly **no** parameters.
- `params=[String]`: strictly **one** `String`.
- `params=ANY`: any number and types of parameters.
- `params=startsWith([String])`: the first parameter is `String`, with possible additional parameters **if the DSL actually supports it**.

These carry distinct meanings. A common mistake is using a broad "any parameter list" pattern when intending to select only `run()`.

### 7.2. Type Wildcards and Name Wildcards Are Two Separate Filters

"Class belongs to a package" is not equivalent to "method starts with the name `save`." The two rules should be combined explicitly:

```text
type matches a defined set of storage APIs
AND method name starts with "save"
AND parameters exactly [String]
AND NOT type belongs to internal diagnostics
```

When using a real DSL, check whether a package pattern includes subpackages, nested classes, or subtypes. Do not infer the meaning of glob/regex symbols from another language.

## 8. Type at Call Site Differs from Type at Execution

Suppose:

```java
// Illustrative code, not a complete file.
interface Processor {
    void process(String data);
}

class FileProcessor implements Processor {
    @Override
    public void process(String data) { }
}

class NetworkProcessor implements Processor {
    @Override
    public void process(String data) { }
}

void handle(Processor processor) {
    processor.process("x");
}
```

A call site `processor.process("x")` written through the **static type `Processor`** can lead to execution in **`FileProcessor` or `NetworkProcessor`** depending on the runtime object.

Therefore:

- A filter for a **method call join point** can rely on the method referenced on the caller side.
- A filter for a **method execution join point** can rely on the running implementation class.
- If an engine provides only one kind of join point, you cannot assume it has complete metadata from the other side.
- An interface contract does not automatically cause every weaving/interception style to cover all implementations and calls accurately.

**When designing type-based rules, always clarify whether you need to match the declaring type, compile-time type, runtime target type, or an entire hierarchy.** This is a decision about pointcut semantics, not merely choosing a class name string.

## 9. Overriding and Inherited Methods

```java
class BaseExporter {
    public String export(String id) {
        return "base:" + id;
    }
}

class CsvExporter extends BaseExporter {
    @Override
    public String export(String id) {
        return "csv:" + id;
    }
}
```

Both methods are named `export` and take a `String` parameter, but their declaring types differ. Dynamic dispatch can select the override in `CsvExporter`. A pointcut selecting **declaring type strictly equal to `BaseExporter`** is not implicitly equivalent to selecting **every method with that signature on subtypes of `BaseExporter`**.

If a subclass does not override, the inherited method may still be declared on the parent class. If an interface contains a `default` method, check how the AOP mechanism handles default bodies and proxy methods. You should not look only in `getDeclaredMethods()` of the subclass and conclude no related execution exists.

## 10. Generics and Type Erasure: Source Signature Differs from Runtime Metadata

An example:

```java
interface Sink<T> {
    void accept(T value);
}

class StringSink implements Sink<String> {
    @Override
    public void accept(String value) {
        System.out.println(value);
    }
}
```

These are illustrative declarations. Due to **type erasure**, an unbounded type parameter `T` in `Sink<T>` becomes `Object` in the relevant descriptor. The compiler may generate a **bridge method** in `StringSink` to preserve overriding, in addition to the `accept(String)` method written by the programmer.

Consequences for pointcuts:

- `Method.getParameterTypes()` returns post-erasure types, which can differ from how a reader sees the type parameter in source.
- `getGenericParameterTypes()` returns `Type` metadata, requiring interpretation of type variables and generic declarations.
- `isBridge()` and `isSynthetic()` help identify compiler-generated methods.
- If the interception mechanism operates on bytecode, you must test bridge method matching and how many times advice runs. Do not assume every engine excludes or merges bridge methods the same way.

The generics case is not a reason to skip signature constraints; it shows you must understand **which level the signature under consideration is taken from**.

## 11. Technical Boundaries: Proxies and Bytecode Weaving

A metadata selection rule can be completely correct, yet **the tool fails to capture the desired join point**.

| Mechanism | Where Can It Observe? | Notes |
| --- | --- | --- |
| Interface-based runtime proxy | Calls that actually pass through the proxy | Direct calls to target and internal calls may bypass advice |
| Subclass proxy | Calls through an intermediate subclass | `final`/`private`/`static` constraints may prevent overriding |
| Compile-time weaving | Code transformed during compilation | Must ensure the build uses the woven artifact |
| Load-time weaving | Classes transformed when loaded by the JVM | Depends on class loader / loading configuration |
| Post-compile weaving | Compiled bytecode transformed | Must verify the exact artifact is processed |

Do not treat a proxy receiving a call as "all method call join points in the program," or treat it as having woven execution into the target body. These concepts are related, but their scopes differ.

### Self-Invocation

```java
class DocumentWorker {
    void run() {
        save("A"); // internal call
    }

    void save(String id) { }
}
```

With a proxy sitting outside the target, `this.save("A")` inside the target usually does not loop back out through the proxy to run the handler again. Model-wise, however, there is still a call expression and an execution. **This limitation belongs to proxy-based interception**, not a universal rule that "self-invocation cannot be a join point" in all AOP.

### Private, Static, Final, and Constructors

These elements have name/signature metadata at the appropriate level, but **interception capability** depends on the join point kind and weaving. Interface dynamic proxies cannot intercept private methods, static calls, or constructors on their own. Bytecode weaving may support other point kinds, though it also does not support everything by default.

## 12. Valuable Secondary Filters

Alongside type + name + Java signature, some systems also support:

| Secondary Filter | Meaning | Things to Watch For |
| --- | --- | --- |
| Return type | Only methods returning `String` or `CompletionStage` | Returning generic or raw type? |
| Visibility | Only `public` methods | Does not mean every public method can be intercepted |
| Static/instance | Select instance methods | Static methods have no instance receiver |
| Annotation | Select methods with metadata like `@Audited` | Annotation on interface or implementation? |
| Runtime argument | Select by runtime type/value of arguments | Differs from declared parameter type |
| Context | Select by call context | Requires control over threads, async, security |
| Exclusions | Skip infrastructure classes or internal methods | Avoid recursion and noisy measurements |

For example, "selecting a method taking `Object` when the runtime argument is `String`" differs from "selecting a method **declaring** a `String` parameter." The same call can satisfy one condition without satisfying the other. This is the difference between **declared type** and **runtime value**.

An annotation by itself also does not trigger AOP. Only when a pointcut reads the metadata and an appropriate weaving/interception mechanism exists does advice execute at the selected points.

## 13. Designing a Pointcut to Match Requirements

Rather than writing an overly broad expression from the start, determine each factor:

1. **Concern:** What behavior does the policy apply to (e.g., auditing document saves)?
2. **Join point kind:** Caller side (*method call*) or callee side (*method execution*)?
3. **Type boundary:** Interface, implementation, exact declaring type, hierarchy, or package?
4. **Method name:** Exact name or a set/pattern? Will renaming break the rule?
5. **Parameter types:** Count, order, primitive/wrapper, arrays, varargs, erasure?
6. **Secondary conditions:** Are return type, visibility, annotations, or runtime context truly needed?
7. **Exclusions:** Which infrastructure methods do not belong to the policy?
8. **Weaving mechanism:** Which call paths are covered, and which bypass?
9. **Testing:** Cases that must match, must not match, exceptions, overloads, overrides, reflection, and internal calls.
10. **Future changes:** Re-verify the selected point set after API refactors.

Pointcuts using overly broad names and types often cause **false positives**: advice runs where it should not. Overly narrow pointcuts or ones tied to a changed signature cause **false negatives**: places needing advice are missed. Both can be serious if the concern is auditing or access control.

### Example Test Matrix

Suppose the rule is:

```text
declaring type = DocumentOperations
name           = save
parameterTypes = [String]
```

| Method | Type | Name | Parameters | Result |
| --- | --- | --- | --- | --- |
| `DocumentOperations.save(String)` | True | True | True | **Selected** |
| `DocumentOperations.save(int)` | True | True | False | Not selected |
| `DocumentOperations.find(String)` | True | False | True | Not selected |
| `DocumentOperations.save(String, boolean)` | True | True | False | Not selected |
| `CustomerOperations.save(String)` | False | True | True | Not selected |
| `DocumentOperations.save(String[])` | True | True | False | Not selected |

The table describes **matcher logic** results; it does not prove those methods will execute advice at runtime. Integration tests must invoke through the actual AOP mechanism while also verifying that non-matching paths have no advice.

### When Multiple Aspects Match Together

If both an `Audit` aspect and a `Timing` aspect select `save(String)`, both advices may be applied. **Pointcuts decide whether to select; precedence decides the order of advices when they match together.** If there are multiple around advices on a call, they may nest. Ordering affects timing scope, context, and error handling; do not assume every engine shares the same default order.

## 14. Advanced Cases to Verify

### 14.1. Signature Changes After Refactoring

Changing `save(String)` to `save(DocumentRequest)` can cause an old pointcut to stop matching. Adding an overload `save(String, boolean)` will not make an exact rule automatically select the new overload. Changing interfaces or moving a method up to a base type can alter the declaring type. Therefore, API changes must trigger verification of the matched set.

### 14.2. Compiler-Generated Bytecode

Bridge and synthetic methods can appear in bytecode even though they are not visible as ordinary hand-written methods. A matcher relying solely on name/parameters without considering `isBridge()`/`isSynthetic()` may observe a different scope than expected in some mechanisms. Always verify against compiled artifacts and real runtime execution.

### 14.3. Reflection and Method Handles

A method body can execute via reflection without a direct `target.save(...)` expression at the source caller. A pointcut on target execution and a pointcut at the `Method.invoke(...)` call site are two distinct boundaries. Support for each boundary depends on weaving.

### 14.4. Async Work and Completion After the Call

If a method submits a task and returns a `CompletableFuture`, timing advice around the **task submission** call does not necessarily measure **task completion time**. Selecting the right type/name/signature of the submit method is insufficient if the goal is measuring task execution; you need to select or track the proper completion boundary.

### 14.5. Recursion, Advice, and Side Effects

A recursive method produces multiple executions; internal calls may bypass a proxy. If an around advice proceeds multiple times, an operation with side effects can also execute multiple times. A pointcut selecting the **right method** does not guarantee safe behavior if the advice has the power to skip or repeat the operation.

## 15. Common Mistakes

1. **Using only the method name**, causing unrelated overloads/types to match.
2. **Confusing return type as part of the Java signature**, even though it can only be an additional pointcut filter.
3. **Forgetting parameter order/count**, treating `process(String, int)` like `process(int, String)`.
4. **Treating `int` and `Integer` as the same declared type** because Java supports boxing/unboxing.
5. **Treating array and varargs as two valid overloads** with the same element type.
6. **Confusing declaring type with runtime target type**, missing inherited/overridden methods.
7. **Using overly broad wildcards**, inadvertently applying advice to methods added later.
8. **Assuming every method matching metadata is intercepted by advice**, ignoring weaving/proxy scope.
9. **Ignoring generics erasure and bridge methods**, leading to wrong matching on real bytecode.
10. **Failing to test direct or internal call paths**, where proxies may be bypassed.
11. **Renaming/changing method signatures without updating pointcut tests**, creating false negatives.
12. **Failing to exclude advice infrastructure**, causing advice to call back into its own join point and trigger reentrancy.

## 16. Practice Exercises

1. In `PointcutSelectionDemo.java`, change `parameterMatches` from `String.class` to `int.class`. Predict and run to verify which method gets the `[advice]` line.
2. Remove the parameter condition, keeping only type and name. Why do both `save(String)` and `save(int)` get advice?
3. Add `save(String, boolean)` to the interface and implementation; prove that the original rule does not select the new method.
4. Add a `CustomerOperations` interface with `save(String)` and propose a matcher that properly excludes it using a type condition.
5. Rename `save(String)` to `persist(String)`. Design a regression test that detects the old pointcut no longer covers the save behavior.
6. Use reflection to compare `getDeclaredMethods()` and `getMethods()` on a class inheriting a public method.
7. Check `isVarArgs()` for both declarations `String[]` and `String...` in **two separate methods/classes** to avoid duplicate-signature errors.
8. With `Sink<T>`/`StringSink`, use reflection to print `getParameterTypes()`, `isBridge()`, and `isSynthetic()`; explain the output.
9. Call `target.save("DOC-7")` directly and then via `service.save("DOC-7")`. Why does the first case have no advice despite matching the signature?
10. Write a table with at least five "must be selected" methods and five "must not be selected" methods for a specific policy, then test at runtime to catch both false positives and false negatives.

**Self-check:** Do `save(String)` and `save(int)` have the same Java signature? Is `getDeclaringClass()` always the target's runtime class? Why can return type be a pointcut condition without belonging to the Java signature? Does a matcher returning `true` prove a proxy caught every call?

## Conclusion

**Selecting join points by type, name, and signature** gives aspects a clear and verifiable scope. **Type** identifies the relevant API/implementation, **method name** identifies the operation, and the **parameter type list** distinguishes overloads according to Java rules. Conditions such as return type, visibility, or annotations can supplement selection when supported by the mechanism, without altering the definition of a Java signature. To apply safely, always account for inheritance, polymorphism, generics, call/execution boundaries, and weaving/interception paths, while maintaining tests for both matching and non-matching points after every refactor.
