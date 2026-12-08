# Distinguishing Compilation Errors, Weaving Errors, and Runtime Errors in AOP Architecture

> **Learning objective:** Identify the three critical failure groups when building programs with Aspect-Oriented Programming (AOP): **compilation errors**, **weaving errors**, and **runtime errors**. Understand that aspect weaving can occur at multiple different times; trace errors from messages, pipeline stages, pointcuts, advice, bytecode, class loaders, and execution paths; and apply an evidence-based diagnostic workflow instead of guessing when advice does not run.

## 1. Why Do AOP Programs Have an Extra Error Layer?

In an ordinary Java program, learners easily distinguish:

- **Compilation failure:** source code has syntax, data type, declaration, or language-constraint errors.
- **Runtime-only errors:** for example, a call throws an exception or operates on invalid data.

When applying AOP, there is also **weaving**: combining aspect behavior with the program at sites permitted by the join point model and pointcuts. This raises an additional group of questions:

- Are pointcuts valid and semantically accurate?
- Can advice be attached to the requested join point kind?
- Can the weaver read, analyze, and transform the relevant code?
- Which classes are actually within weaving scope?
- Does post-weaving code still satisfy bytecode/JVM contracts?
- Does advice actually run along the observed call path?

An error can surface **right during build**, **during bytecode processing**, **during class loading**, or **after the program has been running**. Crucially, do not equate **detection stage** with **root cause nature**.

For instance, a bad weaving configuration might only be caught at class-loading time. Logs appear during startup, yet the root cause still lies in **weaving rules**, not necessarily in business method logic.

## 2. Three Error Groups from an Architectural Perspective

| Group | Primary nature | Common symptoms | First investigation direction |
|---|---|---|---|
| **Compilation errors** | Source code rejected by compiler under language and type-system rules | Syntax errors, symbol not found, incompatible types | Source file/line, compiler, classpath, dependencies |
| **Weaving errors** | Unable to apply or validate aspect composition onto target code under the weaving mechanism | Invalid weave point, wrong advice binding, class transform failure, model/weaver limits | Pointcuts, advice bindings, weaving scope, config, and bytecode |
| **Runtime errors** | Program entered runtime yet control/data flow leads to failure | Business exceptions, advice-induced errors, recursion, state bugs, class linkage errors | Stack trace, runtime data, advice order, call paths |

This table aids **root-cause classification**, not a promise that there are always three completely separate tools or phases.

### 2.1. Detection Timings Can Overlap

A weaver operating **during compilation** may report weaving-step errors within the same build command. A load-time weaver may report errors once the application has started. Therefore:

> **A weaving error does not mean an error occurring solely at one moment between compilation and execution.**

Conversely, a `ClassNotFoundException` during class loading can stem from wrong classpath/deployment rather than weaving. Base conclusions on the message, stack trace, class being processed, and exact stage where it occurred.

## 3. Conceptual Pipeline of an AOP Program

A common mental model:

~~~text
Application source + aspect code
              |
              v
       Analyze / compile
              |
              v
    Intermediate code / bytecode
              |
              v
     Find weave points and apply
              |
              v
          Woven code
              |
              v
    Load class / verify / link
              |
              v
         Run program
              |
              v
   Advice, base code, caller, I/O...
~~~

This diagram is **conceptual**. In practice, order and boundaries vary:

- Some AOP systems **weave during compilation**.
- Some AOP systems **weave already-compiled code** afterward.
- Some AOP systems **weave at class load time**.
- Some mechanisms **intercept calls via proxies/interceptors** at runtime without transforming target method bytecode in the same way.

Thus, error classification must match **the architecture in use**. Never force a proxy model to exhibit the exact same bytecode-transformation errors as a code weaver.

## 4. Compilation Errors: Invalid Source Code

Compilation errors occur when the compiler validates code against syntax, types, and required constraints.

An **intentionally invalid** Java snippet solely to illustrate a type error:

~~~java
class CompileErrorExample {
    static int calculate() {
        return "not an integer";
    }
}
~~~

The snippet above **cannot compile** because the method declares return type `int` while the `return` expression is `String`. Running `javac CompileErrorExample.java` makes the compiler reject the code. Exact wording and positions of error messages vary across versions and environments, so do not treat any single stdout/stderr text as a fixed contract.

**This is a Java error**, even if the class sits in an AOP-enabled application. Do not rush to investigate pointcuts when a mistyped `return` line in source already explains the failure.

### 4.1. Familiar Compilation Errors

- Invalid syntax, missing punctuation, or illegal declarations.
- Missing class, interface, method, or variable referenced in code.
- Incompatible parameter types and return types.
- Conflicts in overloads, generics, or modifiers under Java rules.
- Violations of access visibility checked by the compiler.
- Libraries providing aspect APIs missing from classpath/module path.
- Advice code written in Java whose parameter or return declarations violate compilation contracts.

### 4.2. Not Every Pointcut Syntax Error Is Purely a Java Error

If an AOP model has its **own pointcut expression language**, malformed expressions may be reported by a pointcut parser, extended compiler, or weaver. The failure originates in **AOP rule processing**, even if printed during a command named "compile."

Inspect which component layer detected the failure:

~~~text
Java parser / type checker?
Pointcut parser / validator?
Advice binding checker?
Weaving engine?
JVM verifier / linker?
Application code?
~~~

This classification is far more useful than looking only at the name of the process that halted.

## 5. Weaving Errors: Unable to Compose Aspect with Interception Site

**Weaving error** refers to problems analyzing, selecting, binding, or transforming code to execute advice at a supported join point.

Possible causes:

1. **Invalid pointcut expression** per tool syntax/specification.
2. **Advice parameter bindings mismatch** the data the join point can supply.
3. **Unsupported join point kind** in the model or for a particular `around` advice form.
4. **Unable to read, transform, or write classes** in weaving scope.
5. **Bytecode version or JVM environment incompatible** with the weaving tool.
6. **Class already loaded**, and the current mechanism cannot apply changes as requested.
7. **Conflicting weaving rules** or violation of a weaver-imposed constraint.
8. **Class loader/module/access boundaries** causing code composition to fail.
9. **Generated bytecode invalid** and rejected by the JVM verifier, when the error truly originates from transformed code.

Not every tool exhibits all causes above. Some issues are reported as **warnings**, some as **errors**, and some surface only at runtime.

### 5.1. A Valid Pointcut with Zero Matches Is Not Necessarily a Weaving Error

If a pointcut selects `submit*` yet the program only has `cancelOrder()`, the match set can be empty while the weaver completes cleanly.

~~~text
Valid pointcut + zero matching join points
    ≠
Pointcut syntax error
    ≠
Weaving engine failure
~~~

An unmatched pointcut is usually a **coverage or configuration issue**, not automatically a fatal weaver exception. Tools may emit warnings or treat it as an error depending on configuration policy, so avoid jumping to conclusions.

## 6. Pointcut Syntax Error vs. Selection Semantic Error

Consider two conceptual scenarios:

**Scenario A — syntax error:**

~~~text
select method-execution(  // missing required structure
~~~

A proper parser must reject the expression under the tool's grammar.

**Scenario B — valid syntax, wrong scope selected:**

~~~text
select executions named "save*"
~~~

If intent was selecting `submit*`, yet the rule wrote `save*`, the expression may be completely valid. The weaver still runs; advice simply appears **in the wrong places** or **not at all**.

Lesson:

- **Syntax error:** written expression does not belong to the valid expression grammar.
- **Semantic/configuration mismatch:** expression is accepted yet expresses the wrong intent.
- **Coverage failure:** mechanism fails to intercept desired execution paths.

These three issues can produce the same symptom ("advice not seen"), yet require different fixes.

## 7. Advice Bindings Can Be Incompatible with Join Points

Advice may need to receive:

- Call arguments.
- Target or receiver object.
- Signature of the interception point.
- Return value.
- Exception exiting a boundary.

However, which data can be bound depends on join point kind and advice kind. For example:

- **`before`** advice cannot assume the return value of an unexecuted invocation already exists.
- A constructor has no ordinary return type like a Java method.
- A field get/set join point (if supported) does not have the same parameter list as method execution.
- Binding data by parameter name can face metadata and pointcut-language limits.

If the tool validates bindings at weave time, it can reject advice demanding non-existent data or invalid types.

**Do not conclude every mismatch is caught before runtime.** Some errors are only checked when a dynamic pointcut matches or when an adapter receives real data.

## 8. Unsupported Join Point Kind Differs from Condition Mismatch

This is a critical architectural distinction.

**Case 1 — unsupported:** Mechanism observes only method calls through a proxy, yet the requirement is intercepting **direct field assignment**.

**Case 2 — unmatched:** Model supports method execution, yet the pointcut selects only the name `save`, while the real method is `send`.

**Case 3 — unwoven:** Tool handles method execution and the pointcut is right, yet the target class is excluded from weaving scope.

| Case | Core issue | Action needed |
|---|---|---|
| Join point kind unsupported | Model limitation | Change interception boundary or pick suitable mechanism |
| Point supported yet unmatched | Pointcut condition | Fix selection expression, test positive/negative cases |
| Point matches yet code unwoven | Weaving scope/config | Verify class list, class loaders, processing order |
| Point woven yet never occurs | Execution flow | Trigger real run path, check dynamic conditions |
| Advice ran and threw error | Runtime behavior | Read stack trace, check return/throw handling and advice order |

Never use "no logs" as proof the weaver failed. First prove a **matching event** actually occurred on an **intercepted path**.

## 9. Compile-Time Weaving: Weaving Errors Surface Right at Build Time

With **compile-time weaving**, aspect processing can happen alongside source compilation. One build command may simultaneously:

1. Parse syntax and type-check source.
2. Parse pointcuts and advice.
3. Identify appropriate locations to compose code.
4. Emit woven bytecode.

If step 1 fails, it may be a Java compilation error. If steps 2/3/4 fail, the cause may be **weaving**, even inside **the same build run**.

### 9.1. Consequences for Reading Build Logs

When a build command reports "failed," check:

- Does the message point to **Java source** or a pointcut expression?
- Does the stack trace start in the **compiler** or **weaving component**?
- Does the issue concern a specific class being transformed?
- Does it report "cannot apply advice," "binding mismatch," or "unsupported version"?
- Are there multiple errors where the first error causes cascading downstream errors?

Only after identifying the failing stage can you choose the right fix direction.

## 10. Post-Compile / Binary Weaving: Code Compiled Yet Cannot Be Woven

Some architectures weave **already-compiled input bytecode**. Then:

~~~text
Valid Java source
        |
        v
    initial .class
        |
        v
   Binary weaving
        |
        v
    woven .class
~~~

A project can pass `javac` cleanly yet fail binary weaving because:

- Class files have a structure/version incompatible with the weaver.
- A dependent library or class metadata needed for analysis is missing.
- Writing outputs lacks permissions or is misconfigured.
- An aspect rule cannot validly apply to selected bytecode.
- The weaver hits an unsupported generated-code or class construct.

**Do not edit Java source solely because a post-compile step errored** if logs point to compatibility or weaving configuration. Isolate the weaver's inputs/outputs and verify the exact affected class.

### 10.1. Ask Which Code the Weaver Processed

There are three distinct states:

~~~text
Target class not found for processing
Class found yet zero join points matched
Class found and matched, yet weaving failed
~~~

They cannot be handled identically. Zero matches may be completely valid, whereas the third case is a true technical failure.

## 11. Load-Time Weaving: Weaving Errors Can Surface at Application Startup

With **load-time weaving**, the weaver processes classes as they load or when a suitable instrumentation hook intercepts class loading.

This can be depicted as:

~~~text
Application starts
      |
      v
Class loader requests Class X
      |
      v
Weaving / transform hook
      |
      v
Class verifier and linker
      |
      v
Class usable by runtime
~~~

Therefore, startup stack traces can contain errors from the weaver. There is no reason to label every startup error a "business runtime logic bug."

### 11.1. Class-Loading Configuration

Common checks:

- Was the weaving mechanism activated properly?
- Was the class loaded by a class loader inside the expected scope?
- Was the class loaded **before** the weaving mechanism took effect?
- Were certain classes/libraries excluded from the weaving region?
- Does the mechanism support the class-file version emitted by the compiler?
- Are multiple versions of the same AOP runtime/API present on the classpath?
- Does the JVM allow transforming classes at the requested phase?

An application may work with normal calls yet have **no advice** if critical classes bypass the weaving mechanism. That can be a **scope mismatch** rather than an explicit exception.

### 11.2. When to Care About Already-Loaded Classes?

Some techniques transform classes at load time without automatically supporting all **retransformation** cases or structural changes after a class has been defined. Check actual tool constraints instead of assuming toggling config at any moment reweaves already-loaded code.

## 12. JVM Verification, Linkage, and "Boundary" Errors

After code is woven, the JVM still performs verification and linking phases. Errors such as **`VerifyError`**, **`ClassFormatError`**, **`NoClassDefFoundError`**, **`NoSuchMethodError`**, or **`IllegalAccessError`** can arise in various situations.

**Encountering those error names does not automatically prove a weaving bug.** Inspect the cause:

| Symptom | Possibilities to distinguish |
|---|---|
| `VerifyError` | Bytecode violates verification rules; may stem from invalid transform, or from input/another tool |
| `ClassFormatError` | Invalid class file structure; determine whether original or post-transform class |
| `NoClassDefFoundError` | Required class missing at link/run time, or prior class initialization failed |
| `NoSuchMethodError` | Compiled code references a method absent in the runtime class version; often binary mismatch |
| `IllegalAccessError` | Access constraint violated during linking/execution |
| `ExceptionInInitializerError` | Static initializer failed; can be logic bug or interaction with woven code |

If original bytecode runs cleanly yet the same input after weaving throws `VerifyError`, evidence points toward **bytecode transformation / compatibility issues**. Still, draw final conclusions only after inspecting both artifacts and ruling out classpath mismatches.

## 13. Runtime Errors: When Execution Enters Processing Flow

Even after everything compiles, weaves, and loads cleanly, the program can still fail:

- `NullPointerException`, `IllegalArgumentException`, or business errors.
- Advice reading an argument at the wrong index or casting to the wrong type.
- Advice missing `null` checks on target or arguments.
- Around advice **forgetting to call continuation/`proceed`**, skipping business logic.
- Around advice **calling `proceed` multiple times**, creating duplicate side effects when permitted.
- Advice logging or serializing objects and throwing errors itself.
- Advice replacing return values incompatibly or masking original exceptions.
- Nested advices interacting incorrectly regarding order, context, or state.
- A call getting re-intercepted, causing recursion and stack overflow.
- Data races or leaked state under concurrency.

These are examples of **runtime behavior**, yet the source of error can lie in advice or in original business logic. Thus distinguish **"exception in an AOP application"** from **"exception caused by the aspect itself."**

### 13.1. A Runtime Exception Does Not Equal a Weaving Error

If an aspect was woven properly and advice accesses `args[2]` when only two arguments exist, the resulting `ArrayIndexOutOfBoundsException` is a bug in **runtime advice logic**.

The weaver may have worked flawlessly inserting advice at the join point. Do not "fix weaving config" before checking that array indexing.

## 14. Timing Order: Errors in Base Code vs. Errors in Advice

Consider the chain:

~~~text
Caller
  |
  v
Around advice A
  |
  v
Before advice B
  |
  v
Original method
  |
  v
After/finally advice C
  |
  v
Caller
~~~

Errors can occur at multiple spots:

1. **A throws before proceed:** B and original method may not run.
2. **B throws before original method:** business method may never be called.
3. **Original method throws:** error can be observed by C/A if semantics and wrapping structure permit.
4. **C throws during cleanup:** new error can mask the original method's error.
5. **A catches and translates error:** caller sees the translated error, not the initial exception.

There is no single advice ordering across all mechanisms; the example above illustrates a **hypothetical ordered chain**.

### 14.1. Clues in Stack Traces

Seeing intermediary/proxy layers or woven code in a stack trace does not mean that component is the root cause. It may simply be a **wrapping frame** that the business exception passed through.

Locate the **first meaningful error creation site**, message, and `cause` or `suppressed` chain; do not simply pick the first frame named "interceptor."

## 15. Complete Java 17 Example: Simulating Interception Config Errors and Runtime Errors

The example below constructs a **simple, self-contained** model to observe differences:

- **Validating interception plan before creating proxy**: simulating an error at preparation/weaving step when requesting a non-existent method.
- **Creating a valid proxy**: target method exists and adapter works.
- **Business throwing at runtime**: a call with negative `amount` throws an error.
- **Direct path bypassing proxy**: business logic still runs, without printing intercept lines.

**Note:** Java Dynamic Proxy in this example **does not perform bytecode weaving**. `validatePlan` merely simulates checking a weaving plan to teach error classification. Do not label this output a bug of any specific AOP weaver.

Save file **`WeavingDiagnosticsDemo.java`**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class WeavingDiagnosticsDemo {
    public interface Billing {
        String charge(int amount);
    }

    static final class BillingImpl implements Billing {
        @Override
        public String charge(int amount) {
            if (amount < 0) {
                throw new IllegalArgumentException("negative amount");
            }
            return "OK:" + amount;
        }
    }

    record ObservationPlan(String methodName, int parameterCount) {}

    static void validatePlan(Class<?> contract, ObservationPlan plan) {
        if (!contract.isInterface()) {
            throw new IllegalArgumentException("contract must be interface");
        }
        boolean found = false;
        for (Method method : contract.getMethods()) {
            if (method.getName().equals(plan.methodName())
                    && method.getParameterCount() == plan.parameterCount()) {
                found = true;
                break;
            }
        }
        if (!found) {
            throw new IllegalArgumentException(
                    "no matching method: " + plan.methodName()
                    + "/" + plan.parameterCount());
        }
    }

    static Billing wrap(Billing target, ObservationPlan plan) {
        validatePlan(Billing.class, plan);
        return (Billing) Proxy.newProxyInstance(
                Billing.class.getClassLoader(),
                new Class<?>[] {Billing.class},
                (proxy, method, args) -> {
                    System.out.println("[intercept] " + method.getName());
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException wrapped) {
                        throw wrapped.getCause();
                    }
                }
        );
    }

    public static void main(String[] args) {
        System.out.println("phase: configuration");

        try {
            validatePlan(
                    Billing.class, new ObservationPlan("refund", 1));
        } catch (IllegalArgumentException error) {
            System.out.println("[plan-error] " + error.getMessage());
        }

        Billing target = new BillingImpl();
        Billing observed = wrap(
                target, new ObservationPlan("charge", 1));

        System.out.println("[setup] ok");
        System.out.println("[success] " + observed.charge(12));

        try {
            observed.charge(-1);
        } catch (IllegalArgumentException error) {
            System.out.println("[runtime-error] " + error.getMessage());
        }

        System.out.println("[direct] " + target.charge(4));
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac WeavingDiagnosticsDemo.java
java WeavingDiagnosticsDemo
~~~

**Exact stdout:**

~~~text
phase: configuration
[plan-error] no matching method: refund/1
[setup] ok
[intercept] charge
[success] OK:12
[intercept] charge
[runtime-error] negative amount
[direct] OK:4
~~~

### 15.1. Why Does This Not Demonstrate a Real Compilation Error?

The Java file is valid, so `javac` produces classes cleanly. The invalid plan `refund/1` is checked by the program **when running `main`**. It simulates a check during **interception setup**, not a compiler error and not a real bytecode weaving error.

If an AOP tool analyzes bindings/pointcuts at compile time, the corresponding policy could be rejected earlier. Specifics depend on the tool.

### 15.2. Distinguishing `plan-error` from `runtime-error`

`[plan-error] no matching method: refund/1` means **the interception preparation request** found no matching method under the demo's simple rule.

`[runtime-error] negative amount` means **business `charge` was invoked** with invalid data and itself threw `IllegalArgumentException`.

Both lines can appear in the same run yet stem from **two different cause categories**. Do not edit pointcuts when the real error is `amount < 0`.

### 15.3. Why Handle `InvocationTargetException`?

Reflection's `Method.invoke` may wrap exceptions from the target method inside `InvocationTargetException`. The handler unwraps it and rethrows `wrapped.getCause()`.

This lets the caller receive `IllegalArgumentException("negative amount")` in the example. Without proper unwrapping, runtime symptoms can be distorted into reflection/proxy errors. That is a trait of **reflection-based adapters**, not how every weaving engine handles exceptions.

### 15.4. What Does the `direct` Case Show?

`target.charge(4)` returns `OK:4` with no `[intercept]` line. The reason is the call path **does not pass through the proxy**.

This is **not a compilation error**, **not a bytecode weaver bug**, and **not proof the method failed to run**. It is the difference between **paths going through an interception mechanism** and **direct calls**.

If a program requires all calls to be logged, inspect the interception-point architecture rather than looking only for exceptions.

## 16. Errors That Do Not Appear as Exceptions: "Vanishing Advice"

One of the hardest cases is when the program **runs and returns right results** yet expected advice never appears.

There are at least six possibilities:

1. Pointcut is valid yet does not match the name/signature.
2. Dynamic condition evaluates false on that invocation.
3. Observed join point kind is absent from the tool's model.
4. Class lies outside weaving scope or loaded via another path.
5. Caller goes straight to target instead of proxy/interceptor.
6. Code branch containing the join point never executed in the test run.

Additionally, there can be issues in the **logging channel**: advice ran yet log levels filtered it, sinks dropped it, data was sampled out, or events were tagged differently.

Therefore, "no logs seen" is merely a **symptom**. Design observable advice/test hooks with independent counters or events while directly verifying whether the base method ran.

## 17. Investigation Procedure When Advice Does Not Run

Proceed from simple to complex:

1. **Confirm code path:** did the expected business line actually execute?
2. **Confirm join point kind:** is the point to intercept method call, execution, constructor, field access, or another event?
3. **Check support:** does the current mechanism support that point kind?
4. **Check pointcut:** are name, signature, metadata, and AND/OR/NOT conditions right?
5. **Check dynamic conditions:** did argument values/receiver/cflow match this run?
6. **Check weaving scope:** are class/package/module within processing scope?
7. **Check class loading:** did the class load before weaving activated; is runtime config right?
8. **Check runtime path:** did calls pass through proxy/adapter if required by mechanism?
9. **Check advice:** did it execute yet get filtered out or fail before printing?
10. **Check coordination:** did outer advice short-circuit, preventing inner advice from running?

Never change pointcuts, class loaders, advice order, and business logic simultaneously; otherwise you lose the ability to tell **which change solved the issue**.

## 18. Investigation Procedure When Weaving Fails with Clear Errors

When a tool reports it cannot weave, preserve verbatim:

- **Error text and error code**, if present.
- **Stage:** compile-time, binary weaving, or load-time.
- **Class or code location** being processed.
- **Pointcut/advice** thought to be involved.
- **Compiler, JVM, weaving runtime**, and relevant versions.
- **Classpath/module path/class loader** involved.
- **Root cause** in the `cause` chain, not only top-level messages.
- **Input and output artifacts** if safely retained for comparison.

Then categorize:

~~~text
Language / syntax?
Binding / join point kind?
Tool support / bytecode version?
Weaving / loading scope?
Bytecode emission / verification / linkage?
Business code bug after advice ran?
~~~

If a processed class fails verification, inspect both **pre-weave** and **post-weave** artifacts along with JVM/tool versions. Do not alter business logic without proving business code caused the error.

## 19. Diagnosing with Common Java Tools

Standard Java tools help isolate error sources independently of AOP frameworks.

### 19.1. Checking Java Compilation

~~~bash
javac -Xlint:all WeavingDiagnosticsDemo.java
~~~

This asks `javac` to emit extra supported warnings; it does not turn the standard Java compiler into an AOP weaving engine. A file compiling cleanly does not prove pointcuts, aspects, or weaving config are right.

### 19.2. Inspecting Bytecode

~~~bash
javap -c -p WeavingDiagnosticsDemo
~~~

`javap` inspects bytecode of accessible classes. If you have **pre- and post-weaving** artifacts separately, comparing bytecode helps confirm woven code was injected. Seeing no change in one specific class does not by itself prove the whole system went unwoven; interception sites may reside in another class/call site.

### 19.3. Tracking Class Loading on Modern JDKs

~~~bash
java -Xlog:class+load=info WeavingDiagnosticsDemo
~~~

This illustrative command asks the JVM to log extra class-loading details. Output can be huge and environment-dependent; hence **no fixed stdout** is given for it. Class-load logs help find names/sources of loaded classes, yet do not indicate whether pointcuts matched or advice ran.

### 19.4. Checking JVM Verification

In some scenarios you can try:

~~~bash
java -Xverify:all WeavingDiagnosticsDemo
~~~

This requests the JVM verify bytecode under supported mode. It can surface certain class-file defects, yet does not guarantee all AOP semantics are correct.

**Principle:** use tools to **gather hypothesis-driven evidence**, rather than running heaps of flags and blaming whatever log line prints first.

## 20. Beware of Classpath and Binary Compatibility Errors

A system might:

1. Compile against library version A.
2. Weave against metadata/version B.
3. Run against version C.

If versions are incompatible, errors can appear as **linkage errors** at load or invocation time.

A `NoSuchMethodError` can come from the actual runtime class **no longer having a method** referenced by bytecode—perhaps due to swapped libraries, mismatched build branches, wrong version picked by a class loader, or code generation. **There is no reason to blame pointcuts automatically** just because the project uses AOP.

Useful verification checklist:

- Were identical built artifacts used for weaving and running?
- Are duplicate JARs/classes present on classpath or module path?
- Do compiler and runtime use compatible JDKs?
- If generated/woven code exists, was the final output properly packaged and deployed?
- Did the error begin before or after the class was loaded/defined?

## 21. When Is a Runtime Error Truly Caused by Advice?

Common signs:

### 21.1. Assumed Argument Type Mismatch

Advice reads the second argument and casts to `String`, yet runtime passes `Integer`: `ClassCastException` occurs if code omits type checks.

**Fix:** bind explicitly by descriptor, check types, never infer from method names.

### 21.2. `null` or Object Lifecycle

Advice reads `this` or target during initialization before the object reaches expected invariants: NPEs or broken invariants may occur.

**Fix:** determine exact join point kind and observation timing.

### 21.3. Advice Re-Invokes the Intercepted Point

Advice calls a method directly through the same interceptor boundary, causing an infinite loop: advice → method → advice → method.

**Fix:** use continuation/`proceed` per contract; distinguish a fresh call from continuing the current join point.

### 21.4. Advice Throws While Logging

Serialization or `toString()` on arguments throws, causing the caller to receive an observation error instead of the original result.

**Fix:** minimal logging, masking, explicit error policy, test exception paths.

### 21.5. Forgetting Proceed or Calling Multiple Times

Around advice returns a replacement value without proceeding, or retries uncontrollably, dropping or duplicating side effects.

**Fix:** check how many times the base body runs and check idempotency, not just advice counts.

### 21.6. Ordering Errors When Multiple Advices Compose

One advice sets context in `before`, while another reads it before setup or after cleanup.

**Fix:** document outer/inner layers, verify real order, use safe save/restore structures.

## 22. Program Compiles Cleanly Yet Has No Advice: Is It a Runtime Error?

Not necessarily. Distinguish:

~~~text
State A: program compiles, pointcut does not match.
State B: pointcut matches, yet class region is unwoven.
State C: woven, yet code path never ran.
State D: point ran, advice ran, yet sink failed to record log.
State E: advice ran and threw an error.
~~~

Only State E definitely has a **runtime error inside advice**. States A/B are usually configuration/selection/coverage issues. State C can be normal behavior. State D is an observability issue.

Hence diagnostic labels should state not only "compile/weave/runtime" but also **what happened** and **which interception point**.

## 23. Notes on Warnings and Fatal Errors

Some pointcut analyzers report:

- No matching points found for an overly narrow pattern.
- A structural condition impossible to match against an element kind.
- A tool limit or unsupported capability.
- Warnings about types, metadata, or potentially unsafe behavior.

Not every warning fails a build. CI may configure **warnings as errors**, turning warnings into pipeline stoppers.

When seeing a warning line, verify:

1. Does it indicate a **definitely wrong** condition, a possible mistake, or info only?
2. Does current config require stopping the build?
3. Do warned points belong to mandatory coverage requirements?
4. Is an unmatched warning treated as an error by **project policy** or by **tool specification**?

Never blindly silence warnings just to make pipelines green if they warn that critical control policies failed to attach.

## 24. Not Every AOP Tool Transforms Bytecode

A **proxy/interceptor** mechanism can set up an intermediary object and intercept calls passing through it without necessarily transforming the target class like a traditional bytecode weaver.

Therefore, in a proxy architecture:

- Proxy creation or interceptor configuration failures correspond to **interception-mechanism setup errors**.
- Calls bypassing the proxy are a **call-path boundary**, not automatically a bytecode weaving bug.
- Errors inside handlers at runtime are **logic/interceptor errors**.
- Classes lacking interfaces or methods unsupported by the proxy path may be a **design constraint**, not a pointcut syntax error.

Reserve the term **weaving errors** for systems with weaving in the clear sense. When speaking broadly across models, you can say **interception configuration/setup errors** to avoid mislabeling proxies as bytecode weaving.

## 25. Three-Layer Testing to Catch Errors Early

### 25.1. Compilation and Structural Validity Layer

- Java code compiles under target JDK.
- Source has right types, declarations, dependencies, and module paths.
- AOP expressions validated by corresponding compiler/parser when supported.
- Advice bindings and join point kinds have clear contracts.

**Goal:** catch syntax, type, and rule-description mistakes as early as possible.

### 25.2. Weaving / Interception Config Layer

- Weaver runs with right version/config.
- Required classes/call sites are inside scope.
- Post-weaving outputs load and verify cleanly.
- Positive test: a point guaranteed to be intercepted.
- Negative test: a point guaranteed not to be intercepted.
- Unmatched-point warnings evaluated against business requirements.

**Goal:** prove the mechanism actually composes advice into intended places.

### 25.3. Runtime/Integration Layer

- Advice runs at the exact selected join points.
- Return values and exceptions of the original body are preserved when observing only.
- Around advice invokes `proceed` the exact number of times per policy.
- Dynamic data/overloads/annotations/`null` do not break advice.
- Nested/concurrent threads and async tasks do not leak context.
- No unintended re-interception loops.
- Logging does not leak data or break business logic.

**Goal:** verify final behavior, not just green builds or existence of woven code.

## 26. Diagnostic Scenario Matrix

| Symptom | First suspected group | Evidence to gather |
|---|---|---|
| `javac` rejects return type | Java compilation | Source location and declared type |
| Pointcut parser reports invalid notation | AOP expression processing | Rule line and syntax spec |
| Advice binding demands absent data | Weaving analysis/binding | Join point kind and advice parameters |
| Binary weaver cannot read class version | Weaving/compatibility | Class version, JDK, and tool version |
| Startup fails while transforming class | Load-time weaving | Transformer stack trace, class loader, target class |
| `VerifyError` after transformation | Bytecode verification, possibly weaving | Pre/post artifacts and verifier reason |
| `NoSuchMethodError` on call | Binary linkage | Classpath, runtime artifacts, signatures |
| App runs yet no advice seen | Pointcut/weaving/path/logging | A positive/negative test and real path |
| Proxy call logs; direct target call does not | Proxy runtime path | Object reference held at caller |
| Advice throws `NullPointerException` | Runtime logic | Stack trace, join point data at call |
| Business threw yet caller sees logger error | Advice error handling | `cause`/`suppressed`, `finally` blocks |
| Around advice invokes base body twice | Runtime continuation | Counter inside base body, advice ordering |

This matrix offers **initial investigation directions**. Final classification must rely on evidence from the specific system.

## 27. End-to-End Diagnostic Workflow

When receiving a report "Aspect is not working," use this workflow:

1. **Record exact symptom:** build fail, startup fail, call fail, or missing log only?
2. **Identify architecture:** compile-time weaving, binary weaving, load-time weaving, or proxy/interceptor?
3. **Minimal reproduction:** one class, one pointcut, one advice, one clear invocation.
4. **Verify Java compilation:** are source, type resolution, and libraries valid?
5. **Verify AOP analysis:** pointcut syntax, join point model, bindings, and warnings.
6. **Verify weaving scope:** class kinds, load timing, class loaders, bytecode versions.
7. **Verify output:** is there a woven artifact or proof adapter/proxy was created?
8. **Verify runtime path:** do callers actually cross the observed boundary?
9. **Verify execution order:** who wraps whom, does proceed run or short-circuit?
10. **Verify return/throw:** did the error come from base code, advice, logger, or class linkage?
11. **Add to regression tests:** positive case, negative case, runtime errors, and coverage limits.
12. **Document root cause:** distinguish error source from symptom and detection phase.

**Do not change multiple variables at once.** For example, fixing a pointcut, upgrading the JVM, and swapping class loaders simultaneously makes it hard to prove which fix resolved the root cause.

## 28. Weaving Errors Can Surface Late — Use Two-Dimensional Labels

An error may be **weaving in nature** yet **detected at runtime**. Reporting along two dimensions is helpful:

~~~text
Error source:    config/pointcut/weaving/bytecode/runtime logic
Detection phase: compile / binary transform / class loading / invocation
~~~

Example:

~~~text
Error source:    post-transformation bytecode invalid
Detection phase: JVM class verification at class loading
~~~

That description is far clearer than the overly broad phrase "runtime error."

Another example:

~~~text
Error source:    advice reads wrong argument index
Detection phase: runtime invocation
~~~

This is genuinely an advice logic error; do not lump it into "weaving failed" merely because an aspect is involved.

## 29. Self-Check Exercises

### Exercise 1: Compile-Time Weaver Reports Error

A build command using an aspect-integrated compiler reports that an advice binding does not fit the join point. Should this be called an ordinary Java syntax error?

**Answer:** No. The error surfaced during build yet its cause lies in **AOP/weaving constraints**. Check binding messages and join point specifications.

### Exercise 2: No Matching Points

A pointcut is valid yet matches zero methods. The weaver emits no fatal error. Is this definitely a weaver bug?

**Answer:** No. An empty match set can be valid; check pointcut intent and how strictly coverage is required.

### Exercise 3: Startup Fails to Load Class

A class fails only when processed by the load-time transformer. What must you check?

**Answer:** Transformer stack trace, class being loaded, class loader, class/JVM versions, weaving scope, and pre/post artifacts if available. Do not assume the business method ran.

### Exercise 4: Advice Does Not Log Through Target

`proxy.charge(10)` prints the intercept line, `target.charge(10)` does not. Did the Java compiler get it wrong?

**Answer:** No. This is the boundary of **calls through a proxy**; calling the target directly bypasses the handler.

### Exercise 5: Business Error

Advice runs, then `charge(-1)` throws `IllegalArgumentException` due to negative amount. Which error group?

**Answer:** Runtime error from **original business contract/data**; does not prove a weaving error.

### Exercise 6: VerifyError After Weaving

The original class is accepted by the JVM; the post-transformation version triggers `VerifyError`. What should the initial conclusion be?

**Answer:** Suspect an issue in bytecode transformation or compatibility; compare artifacts and verify the environment before drawing final conclusions.

### Exercise 7: Simultaneous Errors

Business throws error A; cleanup advice throws error B so the caller sees only B. Can you locate the cause by editing only the pointcut?

**Answer:** No. Check **exception masking** and advice error policies; preserve/report original errors per contract.

### Exercise 8: Runtime Missing Logs Yet Business Succeeds

List at least four distinct possibilities.

**Suggested answer:** pointcut unmatched; class outside weaving scope; join point kind unsupported; caller bypassed proxy; branch never executed; logger filtered or sink failed.

### Exercise 9: Binary Compatibility

Compilation succeeds, yet running throws `NoSuchMethodError`. Is weaving definitely the culprit?

**Answer:** No. Classpath/runtime artifacts may differ from the version compiled against, or another linkage mismatch occurred. Verify runtime target code.

### Exercise 10: Retry Plan

Around advice handles errors by calling `proceed` once more. The payment system records a duplicate transaction. Is this a weaving error?

**Answer:** Usually a **design/runtime behavior bug of advice and business logic**, unless evidence shows the weaver emitted wrong code. Evaluate idempotency, transactions, and retry policy.

## 30. Checklist Before Reporting an "AOP Error"

- Have I separated **symptoms** from **root causes**?
- Do I know whether the mechanism is compile-time, binary weaving, load-time, or proxy?
- Have I identified whether the failure occurs at **compile**, **transform/load**, or **invoke**?
- Is it a pure Java syntax/type error?
- Is the pointcut valid, syntactically right, and supporting the intended join point kind?
- Do advice parameter bindings match join point data?
- Have I confirmed classes/call sites lie within weaving scope?
- With proxies, do calls truly go through the proxy?
- Can I reproduce it with one positive test and one negative test?
- If an exception occurred, did I read **`cause`** and errors thrown by advice?
- If `VerifyError` or linkage errors occurred, did I check artifacts/versions/class loaders?
- If advice did not run, do I have proof the base code still ran and logging channels work?
- With around advice, is `proceed` called the right number of times and are returns/throws preserved?
- Have I added the reproducer to regression tests to prevent recurrence?

## 31. Conclusion

**Compilation errors** concern source failing language/type rules and resolution. **Weaving errors** concern analyzing, selecting, and composing aspects with code at supported join points. **Runtime errors** concern what happens when the program and advice actually execute: data, state, exceptions, continuations, concurrency, or business outcomes.

These three labels are not three completely separate time windows. A weaver can run during compilation or class loading; a weaving config mistake can surface only at runtime; and a runtime bug can originate in advice rather than the original method.

For accurate diagnosis, always ask two questions: **"Which layer does the issue belong to?"** and **"At which stage was it detected?"** Then verify pointcuts, join point models, weaving scope, runtime paths, and return/throw flows with a small reproducible test case, instead of blaming everything on "AOP is broken."
