# Reading Woven Join Point and Mismatch Messages in AOP

## 1. Goal: Read Diagnostic Messages Instead of Guessing Pointcuts

In Aspect-Oriented Programming (AOP), a **pointcut** selects a set of *join points*, **advice** describes the behavior to execute at those points, and **weaving** or another interception mechanism turns that intent into runtime behavior. A common debugging issue is: the source code contains the aspect, the program still runs, yet logs, audits, metrics, or access controls never appear on the expected method.

To diagnose accurately, distinguish **four layers of evidence**:

1. **Aspect recognized/registered:** the compiler or weaver knows the aspect exists.
2. **A class passed through the weaver:** the class was examined for bytecode transformation, though not necessarily with any matching join point.
3. **A join point was woven:** the weaver applied an advice or related transformation at a specific bytecode location.
4. **Advice actually runs at runtime:** the program executes through the join point, dynamic conditions hold, and the advice execution mechanism works.

These four states are **not synonymous**. A `weaving 'MyClass'` line may only report that the weaver is processing the class, whereas a `weaveinfo Join point ...` line gives more specific information about a woven pointcut match. Yet even a build-time weave message does not prove the current run entered that join point or satisfied dynamic conditions.

This lesson explains how to read **woven point** messages, **mismatch/unmatched advice** messages, and pointcut-splitting techniques to find the root cause. Examples use AspectJ tooling (`ajc`, `-showWeaveInfo`, `-Xlint`) for observation, while the reasoning steps—checking scope, join points, conditions, bytecode, and behavior—apply to AOP in general.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish compiler/weaver messages from runtime advice execution results.
- Read `info`, `debug`, `weaveinfo`, `warning`, and `error` signals in proper context.
- Interpret `adviceDidNotMatch` without over-extrapolating.
- Diagnose pointcuts with wrong join point kinds, wrong signatures, missing classes in weaving scope, or call paths bypassing interception.
- Distinguish `call` and `execution` to know which classfile must be woven.
- Reproduce with controls using a Java 17/AspectJ program, build logs, stdout, and negative tests.
- Design a CI workflow evaluating *weaving evidence* and *runtime evidence* separately.

## 2. From Source Code to Advice Execution: Causal Diagram

~~~text
Aspect/pointcut declaration
          |
          v
Does the compiler/weaver recognize the aspect?
          |
          v
Is the classfile containing the join point in weaving scope?
          |
          v
Does the pointcut match the join point at weave time?
          |
          v
Is advice woven at that join point?
          |
          v
Does runtime actually pass through that join point?
          |
          v
Do dynamic conditions hold?
          |
          v
Advice executes with expected result/count/order
~~~

Effective debugging does not start by blindly rewriting pointcut expressions. Identify the **first step with missing evidence**.

For example:

- If the aspect is not shown as registered: check aspect configuration, artifact paths, and loading mechanism.
- If the aspect is registered but the class is not examined: check include/exclude, classloaders, build modules, `inpath`, or agent setup.
- If the class is examined without expected weave messages: check join point kind, signature, and pointcut conditions.
- If weave lines appear yet runtime emits no events: check whether the path was called, dynamic conditions, advice ordering, exceptions, and the artifact actually running.
- If advice runs with wrong results: check around/before/after contracts, `proceed` count, retries, cleanup, and error transformation.

Always separate **compiler evidence** from **runtime evidence**. A pointcut can have conditions decided only at runtime; build messages alone are insufficient.

## 3. Message Groups and What Each Group Can Prove

| Signal | What It Proves | What It Does **Not** Prove |
| --- | --- | --- |
| `info register aspect X` | Weaver recognized/registered aspect X | X applied advice to a specific target |
| `debug weaving 'Target'` | Weaver is processing Target | Target contains any advice match |
| `weaveinfo Join point '...' ...` | A specific join point received weaving/advice per the message | Runtime entered that point in a specific request |
| `warning adviceDidNotMatch` | Advice matched no join points in the code world known/controlled by this weave pass | Advice can never match in any deployment |
| `warning invalidAbsoluteTypeName` | An absolute type name in the pointcut was not found in the resolved world | Definitely a bug if the type belongs to a module not yet in this build |
| `warning typeNotExposedToWeaver` | Code needed for weaving was not provided to the weaver | Editing the pointcut alone will definitely fix it |
| `error` | Build or weaving failed due to a specific error | Stale artifacts on the classpath disappeared |

Example lines use **abbreviated templates**. Exact wording, log levels, line numbers, paths, classloaders, and join point details can vary across AspectJ versions or compile/load-time weaving modes. **Do not copy an illustrative log as if it were live tool output.**

### Three Mistakes to Avoid Immediately

**Seeing "register aspect" and assuming advice works:** false. That is only registration evidence.

**Seeing "weaving class" and assuming every method in the class is instrumented:** false. The weaver can inspect a class without weaving any advice.

**Seeing "weaveinfo" and assuming every call to the method is observed:** not necessarily. Runtime must execute the woven bytecode, pointcuts may have dynamic checks, the program might load a different classfile version, and an outer advice could short-circuit.

## 4. Enabling Diagnostic Output with AspectJ Tooling

### 4.1 Main Options

For the AspectJ compiler/weaver `ajc`, useful options include:

- `-showWeaveInfo`: prints messages about join points receiving weaving. This is the most concrete signal for checking whether a point was woven.
- `-verbose`: emits broader processing/registration information.
- `-debug`: helpful for weaver debug messages, especially when diagnosing load-time weaving; a class being "processed" does not prove advice was woven.
- `-Xlint` or `-Xlint:warning`: emits diagnostics for potential crosscutting issues.
- `-Xlint:error`: elevates default lint categories to errors when build policy calls for it.
- `-Xlintfile path/to/policy.properties`: sets severity per warning type when fine-grained policy is needed.
- `-log path/to/file`: saves compiler messages to a file for retaining build evidence.

Which options work and how to supply them depend on the compiler/weaver in use; check your actual toolchain version. Do not use `-nowarn` or silence all lint warnings just to "make the build green" while mandatory pointcuts are losing matches.

Example command in an environment with `ajc` installed:

~~~bash
ajc -17 -showWeaveInfo -Xlint:warning \
    -classpath aspectjrt.jar \
    -d out WeaveMessagesDemo.java DiagnosticAspects.aj
~~~

This uses **multi-line bash syntax** with `\`. In shells without line continuation, place options on one line. `-17` specifies Java 17 source/bytecode level when supported by that `ajc` release. `aspectjrt.jar` must point to a compatible runtime; if already on the system classpath, it need not be repeated.

### 4.2 Differences Under Load-Time Weaving

When using **load-time weaving (LTW)**, diagnostic logs relate to a **specific classloader** and when classes are defined. Depending on configuration, corresponding options can be enabled in weaver config or system properties such as:

~~~text
aj.weaving.verbose=true
org.aspectj.weaver.showWeaveInfo=true
~~~

These are example **AspectJ system properties**, not Java source or universal settings for every runtime. In real environments, confirm the weaver/agent is active **before** target classes are loaded. If a class is already loaded, enabling logging afterward does not automatically re-weave that class in all models.

Logs showing one classloader do not mean all classloaders in the application share the same config. Each loader can have distinct include/exclude lists or initialization timing.

## 5. Complete AspectJ Example: One Matching Pointcut, One Non-Matching Pointcut

The following small program produces three pieces of evidence:

1. The first advice matches `execution(void Work.process(String))` and is woven.
2. The second advice selects `execution(void Work.ping(int))`, while the program only defines zero-arg `Work.ping()`; **there is no corresponding join point** in this compilation.
3. At runtime, calling `process("A")` and `ping()` causes only the first advice to print its "advice" line.

**File `WeaveMessagesDemo.java`:**

~~~java
public class WeaveMessagesDemo {
    public static void main(String[] args) {
        Work work = new Work();
        work.process("A");
        work.ping();
    }
}

class Work {
    void process(String value) {
        System.out.println("work=" + value);
    }

    void ping() {
        System.out.println("ping");
    }
}
~~~

**File `DiagnosticAspects.aj`:**

~~~java
public aspect DiagnosticAspects {
    before(): execution(void Work.process(String)) {
        System.out.println("advice:process");
    }

    before(): execution(void Work.ping(int)) {
        System.out.println("advice:ping-int");
    }
}
~~~

**Compile and run commands (Unix-like shell):**

~~~bash
mkdir -p out
ajc -17 -showWeaveInfo -Xlint:warning \
    -classpath aspectjrt.jar \
    -d out WeaveMessagesDemo.java DiagnosticAspects.aj
java -cp "out:aspectjrt.jar" WeaveMessagesDemo
~~~

On Windows, the classpath separator is typically `;`, e.g., `out;aspectjrt.jar`. Both files should be in the working directory or passed with appropriate paths.

**Program stdout when build/weave succeeds:**

~~~text
advice:process
work=A
ping
~~~

**Reading the compile log:** `-showWeaveInfo` is expected to emit a message of the form `weaveinfo Join point 'method-execution(void Work.process(java.lang.String))' ...` for the first advice. Because the second advice has no matching point in these sources, an `adviceDidNotMatch` lint may be emitted. Exact line formatting, paths, order, and warning levels depend on compiler version and lint flags, so **do not assert verbatim fixed stderr**.

The line `advice:ping-int` **cannot appear** in the normal run shown, because no `Work.ping(int)` method exists. This is a signature selection bug, not evidence that all classes were excluded from weaving scope.

### 5.1 Control Run with Plain javac

To verify the difference between woven and unwoven builds, compile **Java only** into an independent directory:

~~~bash
mkdir -p plain
javac -d plain WeaveMessagesDemo.java
java -cp plain WeaveMessagesDemo
~~~

**Plain build stdout:**

~~~text
work=A
ping
~~~

`javac` cannot compile `aspect` syntax in `.aj` files. In a Java-only build, `Work`'s classfile is not woven by AspectJ; the stdout difference reflects exactly that. However, if running in an environment with another load-time weaver enabled, disable that mechanism when performing the plain control run.

### 5.2 Targeted Test After Fixing the Pointcut

To match the real `ping()` method, change the selector from `Work.ping(int)` to `Work.ping()`, then rebuild cleanly into a woven output. That advice can then be woven, and stdout is expected to include an additional line before "ping":

~~~text
advice:process
work=A
advice:ping-int
ping
~~~

This is **the expected outcome if you only fix the pointcut** without changing the printed string literal; `advice:ping-int` remains because of the literal in the advice body. In clearer code, rename the label to `advice:ping` to avoid confusion. This result serves only to prove **matching the signature changes weaveability**, unrelated to the label text.

## 6. Interpreting `adviceDidNotMatch` Correctly

`adviceDidNotMatch` is a typical lint emitted when an advice **has no join points that the compiler/weaver determines could be affected** within the scope being processed.

It commonly suggests:

- Wrong method name or type name in the pointcut.
- Wrong parameter count/types, modifiers, or pattern syntax.
- Pointcut selects `call` while the code's `execution` differs from expectations.
- `within`, `withincode`, annotations, or combined conditions are overly restrictive.
- Classes/JARs containing the target site are missing from the supplied sources/inpath.
- The aspect belongs to a reusable library, while targets will be woven **in a later step or consuming application**.

The last point is especially important: when compiling an **aspect library** without supplying the consuming application code, a "did not match" message can be **valid during the library build**. Neither treat a single warning as proof that production policy is broken, nor ignore all warnings by default.

### 6.1 Three Misconceptions to Avoid

**Wrong:** "`adviceDidNotMatch` means the target method does not exist in any program."  
**Right:** Within the scope visible to the current compile/weave pass, the advice found no matching points; the method may exist in another module/classloader or a later build.

**Wrong:** "No `adviceDidNotMatch` warning means every call is instrumented."  
**Right:** An advice matching **at least one** point does not prove it matches **all** required operations.

**Wrong:** "No `weaveinfo` means there is no advice."  
**Right:** First verify `-showWeaveInfo` was enabled and you are reading the right output/log. Some mechanisms only emit messages within their own build/loader scope; runtime tests verify actual behavior.

### 6.2 When Should Warnings Fail the Build?

Consider **failing the build** when mandatory advice in a self-contained application loses all matches, or when `typeNotExposedToWeaver` indicates a sensitive operation lies outside weaving scope.

Do not apply a blanket "every `adviceDidNotMatch` warning fails the build" rule to reusable aspect libraries without justified exceptions. CI policies should maintain an **owned allowlist**, documenting which advices intentionally do not match at library build time and where they are tested downstream.

If using `-Xlintfile` to tune individual warning levels, never silently disable an entire warning category. For authorization, mandatory auditing, or transactions, a **coverage test** verifying all protected operations is required; a single warning check cannot replace that test.

## 7. Other Useful Warnings

| Lint Name | Practical Interpretation | Investigation Direction |
| --- | --- | --- |
| `invalidAbsoluteTypeName` | Absolute type name not found or unresolvable | Check package, classpath, imports, relocation/renaming, binary compat |
| `typeNotExposedToWeaver` | Type that may need weaving was not provided within weaver control | Check `inpath`, input JARs, modules, and classloaders |
| `unmatchedSuperTypeInCall` | Declared type in `call` differs from static receiver type at call site | Distinguish compile-time receiver type from runtime target |
| `aspectExcludedByConfiguration` | Aspect excluded from weaving config, e.g., via include/exclude | Check config filters and artifact version |
| `adviceDidNotMatch` | Advice found no potential join points | Narrow pointcut, check build inputs, confirm library intent |

**Warning levels and message names should be verified against your weaver version.** They are diagnostic signals, not complete proofs of security or correctness.

An `invalidAbsoluteTypeName` error can appear because a package moved during refactoring. Do not "fix" it by replacing every type with `*` if that makes the pointcut overly broad, touching infrastructure code or sensitive data.

`unmatchedSuperTypeInCall` is an especially valuable clue: in AspectJ, `call` is often constrained by the **static type of the receiver expression at the call site**, not simply the runtime implementation class being invoked. To match based on runtime object type, consider `target(Type)` with appropriate semantics, then verify on actual join points.

## 8. Debugging Pointcuts by Splitting Conditions

A large pointcut expression typically has the form:

~~~text
P = kind && signature && lexicalScope && runtimeContext && exclusions
~~~

If `P` fails to match, rewriting the whole expression by guesswork makes it hard to tell where the issue lies. Instead:

1. **Pick the right join point kind:** e.g., `execution` instead of `call` when weaving a method body.
2. **Restrict to a simple scope:** pick a class/method definitely inside the artifact being woven.
3. **Add signature constraints:** name, return type, modifiers, and parameters; verify the real method via source/bytecode.
4. **Add lexical scope conditions:** `within`/`withincode` matching code placement.
5. **Add dynamic conditions:** `this`, `target`, `args`, `cflow`, or `if` when justified.
6. **Add exclusions:** exclude methods or packages that should not receive advice.
7. **After each step:** perform a clean build, read `weaveinfo`, compare the join point list, then test runtime behavior.

This separation distinguishes **static conditions failing to match** from **dynamic conditions evaluated only at runtime**.

### 8.1 Example of Faulty Boolean Logic in a Pointcut

A single join point cannot simultaneously be both a *method-call join point* and a *method-execution join point*:

~~~java
// Semantically invalid: cannot be both call and execution simultaneously
call(* Work.*(..)) && execution(* Work.*(..))
~~~

This is an **illustrative AspectJ expression**, not a standalone program. To select both join point kinds, use:

~~~java
// Union of both join point kinds
call(* Work.*(..)) || execution(* Work.*(..))
~~~

Be careful: selecting both `call` and `execution` can cause **one business operation** to trigger advice at both the call site and the method body, leading to double counting if your metric tracks logical requests. Define your unit of observation before changing `&&` to `||`.

### 8.2 `this`/`target` Do Not Exist in Every Context

For example, selecting `this(Work)` at a call site inside a `static` method may not match because there is no "currently executing" `this` receiver. Similarly, `target(Work)` does not apply to many constructor-call join points before the object exists. When an unmatched warning occurs, examine the join point kind and context bindings, not only class names.

### 8.3 `args` Is Positional

`args(String)` requires a parameter list matching its pattern; if a method takes more parameters, write an appropriate pattern such as `args(String, ..)` when the first parameter must be `String` followed by others. `args` checks conditions at the join point under runtime semantics and does not replace checking parameter count and order.

### 8.4 `within` Differs from `withincode`

- `within(TypePattern)` restricts by lexical location inside a type.
- `withincode(SignaturePattern)` restricts by lexical location inside the code of a specific member.

For `call` join points, the lexical location belongs to the **caller**; for `execution`, the lexical location belongs to the **executed method body**. Hence `within(Work) && call(...)` can only match call sites written inside `Work`, not calls to `Work` from arbitrary classes.

To intercept *execution* of `Work`'s methods, start with an explicit `execution` pointcut signature rather than writing `within` alone and assuming it catches every call.

## 9. Distinguishing `call` and `execution` When Reading weaveinfo

### 9.1 `execution`: Code Containing the Method Body

`execution(void Work.process(String))` selects the execution of `process`'s body. To insert execution advice, the weaver must process the **bytecode containing that method body**.

An entirely unwoven caller can invoke `Work`'s woven body and trigger execution advice. That is why `method-execution(...)` messages correspond to the method body's location and do not require weaving every caller.

### 9.2 `call`: Code Containing the Call Site

`call(void Work.process(String))` selects the call site, such as:

~~~java
work.process("A");
~~~

If the class containing the call site is woven, `call` advice can appear there **even if the class containing `Work`'s body is unwoven**. Conversely, if the caller is unwoven, `call` advice at that call site will not appear even if `Work`'s body is woven.

Therefore, before investigating an unmatched warning, answer:

- Does the pointcut select method **call** or method **execution**?
- Does the code passed to the weaver include the **caller** or the **target**?
- Which side is `-showWeaveInfo` reporting?
- What is the static receiver type/signature at the call site? Are there overloads/generic bridges?
- Is the same advice applied to both `call` and `execution`, causing double counting?

### 9.3 Direct Calls, Self-Invocation, and Proxies

If the system uses JDK dynamic proxies, direct `target.inner()` calls do not go through the proxy handler; calling `proxy.outer()` followed by `this.inner()` on the target normally does not route back through the proxy. However, with `execution` bytecode weaving on `inner`, internal calls **can still** receive advice.

Consequently, do not use bytecode-weaving `weaveinfo` logs to conclude a proxy is intercepting a method, and do not use a proxy self-invocation test to conclude bytecode weaving failed. Record the exact mechanism and where the pointcut is actually attached.

## 10. Reading a Diagnostic Log Question by Question

Suppose the tool emits the following message groups (this is a **structural simulation**, not a copy of live log output):

~~~text
INFO: aspect registered: AuditAspect
DEBUG: class Work presented to weaver
WEAVEINFO: method-execution(void Work.process(java.lang.String)) received advice
WARNING: adviceDidNotMatch for execution(void Work.ping(int))
~~~

Accurate interpretation:

1. The aspect is registered, so no need to start by asking "was the aspect picked up?".
2. `Work` was presented to the weaver. That line still does not prove every method of `Work` received advice.
3. `process(String)` has a woven join point. Compare against the catalog of points that **must** be woven rather than accepting any random match.
4. `ping(int)` is an unmatched point in the sample program; check the actual method signature, which is `ping()`.
5. Finally, run the program and verify advice side effects, because runtime might run another artifact or never hit the woven point.

A message line may also contain the **advice name**, **owning aspect**, **source/line location**, and **join point kind**. When investigating, capture at least those fields to compare across builds.

## 11. Log-Reading Workflow to Isolate Unmatched Advice

This lesson's purpose is turning **weave diagnostics** into verifiable conclusions rather than repeating the full AOP setup checklist. Record the compiler/weaver version, processed class set, full pointcut, original logs, and artifact version.

1. **Does the aspect appear in registration logs?** If not, you cannot yet conclude the pointcut is wrong; verify aspect path/config first.
2. **Is there evidence the weaver examined the right class or call site?** For `execution`, check the class containing the method body; for `call`, check the class containing the call instruction. Missing input/weaving scope differs from signature mismatch.
3. **Is there a `weaveinfo` for the expected kind and signature?** Check declaring type, return type, parameters/overloads, location, and advice ID; "weaving class" does not guarantee the target method received advice.
4. **Is there an `adviceDidNotMatch` or type-lookup lint?** Check the scope processed by the compiler and dynamic conditions; an unmatched warning in a library build does not itself prove advice will fail to match when weaving the consuming application.
5. **Split each pointcut condition to test hypotheses.** Start with concrete join point kind and signature, then add `within`, `args`, `target`, `cflow`, or exclusions; diff expected vs. actual join points without fixing via overly broad wildcards.
6. **Run a controlled runtime check.** Execute the freshly woven artifact, verifying a positive case triggers advice the expected number of times and a negative case does not; a false dynamic predicate can stop advice from running even when the class is instrumented.
7. **Pinpoint the narrowest root cause.** Explicitly label it as "aspect unregistered," "target out of scope," "wrong signature/kind," "dynamic condition false," or "wrong artifact executed"; fix the right layer and keep logs + regression tests to compare in future builds.

**Report template to retain:** `kind / expected signature / actual signature / aspect registration / class processing / weaveinfo or lint / runtime result / root cause`. A single warning is insufficient to prove coverage; a single `weaveinfo` also does not guarantee callers hit the join point.

## 12. Reading Messages When Dynamic Conditions Exist

Not every condition can be resolved at build time. Pointcuts containing `this`, `target`, `args`, `cflow`, or `if` may require inspecting runtime data.

Conceptual example:

~~~text
execution(* Work.process(..)) && target(Work) && runtimeCondition
~~~

This is a **descriptive expression**; `runtimeCondition` is not a standalone pointcut designator you can copy into AspectJ. It means: `Work.process`'s body is instrumented where it might match, yet the dynamic condition may evaluate to false on a given invocation.

A `weaveinfo` line may be emitted because the weaver installs check logic at the join point; **it does not mean every run enters the advice body**. When testing, exercise both true and false cases, record before/after runtime events, and ensure no advice side effects occur when false.

`cflow` is especially easy to misinterpret: compile-time weaving may set up control-flow check logic, yet only executions inside the matching flow trigger behavior. A test calling the target directly outside that flow will emit no event even though the same method body is woven.

## 13. A Warning May Be Valid, Yet Coverage Gaps Remain Unacceptable

For reusable **library aspects**, an unmatched advice inside the library module can be normal. When the library is applied to a real application, new join points appear. An integration test in the consuming application is needed to confirm match counts and locations.

For **mandatory security/audit aspects**, "advice matched at least one point" is insufficient. Suppose protected operations are:

~~~text
Required = {order.place, order.cancel, order.refund}
Matched  = {order.place, order.cancel}
Missing  = {order.refund}
~~~

Here no `adviceDidNotMatch` warning necessarily appears: the advice matched two points. Yet `order.refund` was missed, violating policy. Therefore:

- Define an **operation catalog** or mandatory point list.
- Compare **Required** against **Matched**.
- Inspect direct call paths, background jobs, callbacks, and self-invocation.
- Apply *default deny* or complementary resource-layer protection when policy requires.
- Treat lint warnings as diagnostic signals rather than replacements for coverage verification.

Where only optional metrics are concerned, missing one point loses visibility without altering business outcomes; still document scope so dashboards do not silently skew.

## 14. Red Flags When Over-Widening Pointcuts

Certain "quick fixes" can mask bugs:

- Replacing `execution(void Work.process(String))` with `execution(* *(..))` to get more weaveinfo: can instrument infrastructure code, causing recursion and overhead.
- Arbitrarily changing `&&` to `||`: expands the join point set unexpectedly, even double-counting both call and execution.
- Removing all `within` conditions: advice can hit libraries or sensitive methods uncontrollably.
- Disabling all `-Xlint`: hides missing-match signals without making advice appear.
- Ignoring `typeNotExposedToWeaver`: when targets lie outside build scope, even a well-named pointcut cannot insert execution advice.
- Adding logs inside advice and treating "saw log" as enough: advice might run twice, alter exceptions, or skip the original method.
- Reading stdout of a single woven demo and generalizing to the whole app: other modules/classloaders may remain unhandled.

The safe rule for fixing is: **use a narrow, provable match point, then expand under control**. Record join point counts before/after and test excluded locations.

## 15. Reproducible CI and Diagnostic Documentation

An investigation report should include at least:

~~~text
Aspect identifier: ...
Advice signature/pointcut: ...
Join point model: call / execution / ...
Expected operations: ...
Runtime entrypoints: ...
JDK + AspectJ compiler/weaver version: ...
Build mode: compile-time / post-compile / load-time weaving
Classpath / aspectpath / inpath / loader: ...
Weave diagnostics enabled: -showWeaveInfo, -Xlint:warning
Relevant weaveinfo: ...
Relevant lint messages: ...
Observed runtime advice invocations: ...
Observed original method invocations: ...
Matched but not required: ...
Required but not matched: ...
Fix and verification: ...
~~~

This is a **report template**, not measured output from a specific app.

In CI, retain compiler output and check:

1. Did any mandatory advice fail to weave?
2. Did the matched join point set grow/shrink unexpectedly after refactoring?
3. Are `adviceDidNotMatch` or unexposed-type warnings backed by approved exceptions?
4. Do all critical operations have runtime tests via real entrypoints?
5. Are there negative/exclusion tests and plain/woven control builds where needed?
6. When changing toolchains or classloaders, was the join point catalog updated/re-verified?

Weaving logs can be large. Keep enough detail for investigation while avoiding leaking sensitive data from advice into logs. Do not place request bodies, access tokens, passwords, or unnecessary identifying IDs into metric names or debug messages.

## 16. Common Reasoning Errors

**"Seeing a `weaving class` line means advice was definitely woven."** False. A class processed by the weaver may have zero matching join points; inspect specific `weaveinfo` lines.

**"One `weaveinfo` line means every method in the class has advice."** False. `weaveinfo` refers to a specific join point and must be checked against the protected operations list.

**"An `adviceDidNotMatch` warning means the program is definitely broken."** Not necessarily for aspect libraries or incomplete code worlds. For mandatory advice in a full application build, however, investigate immediately.

**"No warning means no join point was missed."** False. Advice can match one point while missing many other operations.

**"`call` and `execution` are the same location."** False. `call` attaches to the call site; `execution` attaches to the method body. Weaving scope may cover one without covering the other.

**"No log at runtime means the compiler did not weave."** Not necessarily. Execution might not reach that code, dynamic conditions may be false, the wrong artifact might be running, the log collector might not have flushed, or outer advice short-circuited.

**"Self-invocation always skips advice."** False when the method body is bytecode-woven for execution advice. Bypass behavior of one proxy type does not apply to all AOP.

**"Deleting a pointcut condition so the warning disappears is a safe fix."** Not necessarily. It can introduce false positives, overhead, or alter unintended methods.

## 17. Practical Checklist

- [ ] Identified the AOP mechanism: proxy, compile-time, post-compile, or load-time weaving.
- [ ] Identified the join point kind: `call`, `execution`, or another kind.
- [ ] Aspect is actually picked up by the compiler/weaver and not excluded by config.
- [ ] Bytecode containing the join point is actually inside weaving scope.
- [ ] Enabled and read `-showWeaveInfo` for the build under inspection.
- [ ] Reviewed `-Xlint` and the cause of `adviceDidNotMatch` when present.
- [ ] Checked `invalidAbsoluteTypeName`, `typeNotExposedToWeaver`, and related warnings.
- [ ] Decomposed the pointcut into kind, signature, lexical scope, dynamic context, and exclusions.
- [ ] Distinguished static conditions from conditions evaluated only at runtime.
- [ ] Tested that advice runs the right number of times and the original method runs the right number of times.
- [ ] Added positive tests, negative tests, and regressions for renames/package/signature changes.
- [ ] Checked proxy/direct/self-invocation/job/callback paths where applicable.
- [ ] Maintained woven/plain control builds or equivalent artifact evidence.
- [ ] Compared the **required** set against the **actually matched** set rather than looking for any single `weaveinfo`.
- [ ] Did not silence warnings or widen wildcards just to make the build pass.
- [ ] Final report records log source, toolchain versions, classpath, and reproduction steps.

## 18. References

- [AspectJ Problem Diagnosis Guide](https://eclipse.dev/aspectj/doc/latest/pdguide/pdguide.html) — compiler/weaver messages, `-showWeaveInfo`, lint, and pointcut decomposition techniques.
- [AspectJ ajc Compiler/Weaver Guide](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html) — `-showWeaveInfo`, `-Xlint`, `-Xlintfile`, build, and classpath options.
- [AspectJ Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html) — join point model, pointcut and advice semantics, weaving limits.

## 19. Conclusion

**Reading weaving messages accurately means reading the right level of evidence.** Registered aspect, class passed to weaver, woven join point, and live advice execution are four separate states to verify independently. `-showWeaveInfo` confirms which points were woven; `-Xlint` reveals mismatches, type errors, or insufficient weaving scope; runtime tests prove the real program passes through advice and preserves its contract. For AOP affecting security or data integrity, also **compare the required operation set against the actual join point set** to catch missed points that emit no explicit warning.