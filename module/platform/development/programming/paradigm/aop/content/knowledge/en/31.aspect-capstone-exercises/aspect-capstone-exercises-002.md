# Capstone Exercise: Designing a Logging Aspect with Explicit Inclusion and Exclusion Scopes

## 1. Exercise objectives

This exercise asks you to build a **logging aspect** in *Aspect-Oriented Programming (AOP)* with an intentional join point selection policy. The result must not only log permitted methods, but also **prove that excluded methods produce no logs**.

Upon completion, learners should be able to:

1. Distinguish **join point**, **pointcut**, **advice**, **weaving**, and ordinary program calls.
2. Design a pointcut with **positive scope (inclusion)** and **negative scope (exclusion)**, with a clear rationale for each condition.
3. Avoid overly broad wildcards like `execution(* *(..))` and avoid relying solely on method names that change during refactoring.
4. Use intentional metadata to indicate methods eligible for logging, while still providing an **explicit opt-out mechanism** even when already marked.
5. Preserve return values, exceptions, and business flow; prevent advice from triggering itself infinitely.
6. Write tests containing both **must-match** and **must-not-match** cases, inspect the weave report, and run the actual woven artifact.
7. Explain performance costs, rules against logging sensitive data, and limitations of the chosen AOP mechanism.

The hands-on example uses **Java 17+ with the standalone AspectJ compiler/weaver** as a bytecode-level AOP implementation. Pointcut conditions and supported join point sets may differ in other AOP mechanisms; this lesson does not assume every proxy/interceptor can select method execution the way bytecode weaving does.

## 2. Problem statement

Suppose an order-management application has three kinds of operations:

- **Audited business operations:** submitting an order, an operation that may fail. Must log at start, upon success, and upon exception.
- **Normal or exempted operations:** previewing an order or running maintenance tasks that should not be logged. They must produce no audit lines even though they live in the same service class.
- **Internal technical operations:** methods in an internal package may carry the logging marker, yet the entire package belongs to an exclusion zone.

Design an aspect named `AuditAspect`. Instead of logging an entire package, the exercise uses **two marker annotations** and a package exclusion condition.

**Selection rules:** a method execution is logged if and only if **all of the following hold simultaneously**:

1. It is a `public` method of a type in `demo.shop.service` or a subpackage.
2. It carries the `@Logged` annotation.
3. It does **not** carry the `@NoLog` annotation.
4. It does **not** belong to `demo.shop.service.internal` or its subpackages.

These clauses form an intersection: if any single condition fails, advice must not run. To avoid misconception, the `@Logged` marker declares the developer's logging intent—it is **not** an automatic weaving mechanism; only the pointcut plus weaver connects the marker to advice.

**Logging rules:** at each selected execution join point, print one line `AUDIT START: <method>` before running. If the method completes normally, print `AUDIT OK: <method>`; if it exits via an exception, print `AUDIT ERROR: <method> - <exception-class>`. Do not log argument values, return values, stack traces, or sensitive data in this example.

**Business rules:** business code still executes exactly once. Return values remain unchanged; exceptions are neither swallowed nor turned into success states. Advice only writes illustrative logs to stdout.

### 2.1. Acceptance matrix

| Join point | @Logged | @NoLog | Location | Expected |
|---|---:|---:|---|---|
| `OrderService.submit(String)` | Yes | No | `service` | **Logs START + OK** |
| `OrderService.preview(String)` | No | No | `service` | **No log** |
| `OrderService.maintenance(String)` | Yes | Yes | `service` | **No log** due to exclusion marker |
| `InternalJobs.ping()` | Yes | No | `service.internal` | **No log** due to excluded package |
| `OrderService.fail()` | Yes | No | `service` | **Logs START + ERROR**, preserves exception |
| Any other method not satisfying all conditions | Any | Any | Any | **No log** |

These are the acceptance criteria. A solution that prints logs for `submit` but also prints logs for `preview` **does not pass**.

## 3. Analysis before writing code

### 3.1. Why separate positive scope and exclusions?

An expression like `execution(public * demo.shop.service..*.*(..))` can select too many methods merely because they reside in the same package. An expression like `execution(* *.submit(..))` can stop working once `submit` is renamed to `confirm`. Combining **type/package scope** with an **audit-meaningful annotation** as the primary condition is far clearer.

Conversely, `@Logged` alone is not enough: a marker might be copied onto a helper or a new internal class. `!within(demo.shop.service.internal..*)` explicitly guards the technical boundary. `@NoLog` provides an opt-out that can be reviewed right at the method declaration.

In this exercise, precedence in meaning is an **AND combination with negation**: `@NoLog` always disqualifies a method, even when `@Logged` is present.

### 3.2. Why use method execution?

The goal is to log every time **the business method body actually executes**. AspectJ's `execution(...)` pointcut fits that goal: it weaves advice at the method execution join point. `call(...)` selects the call site and behaves differently when callers lie outside weaving scope. Proxy-based interception also depends on whether calls pass through the proxy. When switching AOP mechanisms, re-verify semantics rather than copying pointcuts by name.

### 3.3. What must the logging aspect do?

- Obtain the method name from join point metadata; do **not** serialize all `args`.
- Print clear START/OK/ERROR lines and maintain proper ordering around business execution.
- Ensure logging code itself does not fall inside the selected method set. Here, the aspect lives in `demo.shop.aspect`, outside the positive scope `demo.shop.service..*`.
- Never re-invoke the target method from advice. If `around` advice is ever needed, know the exact `proceed()` count; for the current requirements, before/after advice suffices.

## 4. Runnable Java 17+ source code

Work independently in a directory named `aop-logging-lab`. Use this structure:

```text
aop-logging-lab/
├── src/
│   └── demo/
│       └── shop/
│           ├── Main.java
│           ├── audit/
│           │   ├── Logged.java
│           │   └── NoLog.java
│           ├── aspect/
│           │   └── AuditAspect.aj
│           └── service/
│               ├── OrderService.java
│               └── internal/
│                   └── InternalJobs.java
└── tools/
    ├── aspectjtools-1.9.24.jar
    └── aspectjrt-1.9.24.jar
```

The `.java` files are valid Java; `AuditAspect.aj` uses AspectJ aspect syntax and must be compiled with **`ajc`**, not plain `javac`. The example JARs use matching **AspectJ 1.9.24** versions; verify toolchain compatibility with your Java environment before using them in a real project.

### 4.1. Marker for methods that must be logged

Create `src/demo/shop/audit/Logged.java`:

```java
package demo.shop.audit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface Logged {
}
```

This marker states that a method *may* be audited, subject to additional pointcut constraints. `RetentionPolicy.RUNTIME` preserves the annotation in runtime metadata; some weaving forms can inspect annotations at compile time and have their own requirements, yet using explicit retention avoids assuming every annotation survives until runtime.

### 4.2. Explicit exclusion marker

Create `src/demo/shop/audit/NoLog.java`:

```java
package demo.shop.audit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
public @interface NoLog {
}
```

A method carrying both `@Logged` and `@NoLog` must **be excluded** from logging. Do not infer that method annotations are automatically inherited on overrides as a general rule; production code must verify annotation placement and matcher semantics on the concrete implementation.

### 4.3. Service class with four control behaviors

Create `src/demo/shop/service/OrderService.java`:

```java
package demo.shop.service;

import demo.shop.audit.Logged;
import demo.shop.audit.NoLog;

public final class OrderService {
    @Logged
    public String submit(String id) {
        return "SUBMITTED:" + id;
    }

    public String preview(String id) {
        return "PREVIEW:" + id;
    }

    @Logged
    @NoLog
    public String maintenance(String id) {
        return "MAINTENANCE:" + id;
    }

    @Logged
    public void fail() {
        throw new IllegalStateException("rejected");
    }
}
```

Observations:

- `submit` and `fail` satisfy the selection rules.
- `preview` lacks the marker, so it is not selected.
- `maintenance` intentionally carries **both markers** to force verification of real exclusion behavior. In production, review why an exemption is allowed rather than accidentally copying annotations.

### 4.4. Internal package with marker but excluded from logging

Create `src/demo/shop/service/internal/InternalJobs.java`:

```java
package demo.shop.service.internal;

import demo.shop.audit.Logged;

public final class InternalJobs {
    @Logged
    public String ping() {
        return "PONG";
    }
}
```

`ping` carries `@Logged` and resides beneath `demo.shop.service`. Based solely on positive scope and annotation, the method would match. The condition `!within(demo.shop.service.internal..*)` must exclude this exact method.

### 4.5. Aspect containing inclusion and exclusion conditions

Create `src/demo/shop/aspect/AuditAspect.aj`:

```java
package demo.shop.aspect;

public aspect AuditAspect {
    pointcut selectedServiceMethod():
        execution(public * demo.shop.service..*.*(..))
        && @annotation(demo.shop.audit.Logged)
        && !@annotation(demo.shop.audit.NoLog)
        && !within(demo.shop.service.internal..*);

    before(): selectedServiceMethod() {
        System.out.println(
            "AUDIT START: " + thisJoinPointStaticPart.getSignature().getName());
    }

    after() returning: selectedServiceMethod() {
        System.out.println(
            "AUDIT OK: " + thisJoinPointStaticPart.getSignature().getName());
    }

    after() throwing(Throwable error): selectedServiceMethod() {
        System.out.println(
            "AUDIT ERROR: " + thisJoinPointStaticPart.getSignature().getName()
            + " - " + error.getClass().getSimpleName());
    }
}
```

**Explanation of each clause:**

| Condition | Meaning | If omitted |
|---|---|---|
| `execution(public * demo.shop.service..*.*(..))` | Only public method executions of types in the business namespace | Risks intercepting methods outside this boundary |
| `@annotation(demo.shop.audit.Logged)` | Method must be intentionally marked | `preview` and other public methods in the namespace could be logged |
| `!@annotation(demo.shop.audit.NoLog)` | Opt-out marker takes exclusion precedence | `maintenance` would be logged |
| `!within(demo.shop.service.internal..*)` | Excludes all code inside the internal package and subpackages | `InternalJobs.ping` would be logged |

`&&` is intersection and `!` is pointcut negation. In this AspectJ syntax, `..` in the type pattern covers subpackages; verify actual matched points via the weave report. Using `within` here applies specifically to method executions in matching lexical types—it does not automatically enforce the policy across arbitrary class loaders or other AOP tools.

**Why three advice?** `before` runs before the method body; `after() returning` runs only on normal completion; `after() throwing` runs when the method exits via a matching exception. Thus `around` is unnecessary merely for logging, while return/exception flow stays intact without calling `proceed` manually.

In this single-threaded example printing directly to stdout, log order is deterministic. In multi-threaded applications, logs across requests can interleave; tests should not infer correctness solely from global line order.

### 4.6. Entry point to observe output

Create `src/demo/shop/Main.java`:

```java
package demo.shop;

import demo.shop.service.OrderService;
import demo.shop.service.internal.InternalJobs;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        OrderService orders = new OrderService();
        InternalJobs internal = new InternalJobs();

        System.out.println(orders.submit("A-17"));
        System.out.println(orders.preview("A-17"));
        System.out.println(orders.maintenance("M-1"));
        System.out.println(internal.ping());

        try {
            orders.fail();
        } catch (IllegalStateException exception) {
            System.out.println("CAUGHT:" + exception.getMessage());
        }
    }
}
```

This code never invokes `AuditAspect` manually. Once the classes are properly woven, `submit` and `fail` automatically trigger advice at their execution join points.

## 5. Compiling and weaving from source

JDK 17+ and two matching AspectJ JARs are required. The example commands below use a **POSIX shell** (suitable for Linux/macOS/Git Bash). Download compiler and runtime from Maven Central:

```bash
mkdir -p tools build/woven

curl -fLsS \
  https://repo.maven.apache.org/maven2/org/aspectj/aspectjtools/1.9.24/aspectjtools-1.9.24.jar \
  -o tools/aspectjtools-1.9.24.jar

curl -fLsS \
  https://repo.maven.apache.org/maven2/org/aspectj/aspectjrt/1.9.24/aspectjrt-1.9.24.jar \
  -o tools/aspectjrt-1.9.24.jar
```

Next, run the AspectJ compiler targeting Java 17. Start from a **clean** output—for example, remove only this lab's `build/woven` before a fresh run once sure nothing needed is inside. The command below assumes `build/woven` contains no stale classes from an earlier build:

```bash
java -cp tools/aspectjtools-1.9.24.jar \
  org.aspectj.tools.ajc.Main \
  -17 -encoding UTF-8 \
  -classpath tools/aspectjrt-1.9.24.jar \
  -showWeaveInfo \
  -d build/woven \
  src/demo/shop/audit/Logged.java \
  src/demo/shop/audit/NoLog.java \
  src/demo/shop/service/OrderService.java \
  src/demo/shop/service/internal/InternalJobs.java \
  src/demo/shop/Main.java \
  src/demo/shop/aspect/AuditAspect.aj
```

Points to verify:

1. Compiler exit code is `0`; no syntax or classpath errors.
2. `-showWeaveInfo` reports advice woven into the join points of `submit` and `fail`.
3. No advice matches `preview`, `maintenance`, or `InternalJobs.ping`.
4. Output classfiles actually reside in `build/woven`; runtime execution must load from here.
5. Compiler version and target JDK remain consistent in CI.

Do not rely on exact wording in the weave report because log formatting can vary across AspectJ releases; verify the **set of join points** and test behavior.

Run:

```bash
java -cp "build/woven:tools/aspectjrt-1.9.24.jar" demo.shop.Main
```

**Expected application stdout**:

```text
AUDIT START: submit
AUDIT OK: submit
SUBMITTED:A-17
PREVIEW:A-17
MAINTENANCE:M-1
PONG
AUDIT START: fail
AUDIT ERROR: fail - IllegalStateException
CAUGHT:rejected
```

The compiler may print its own weaving messages **during the build step**, which are not part of the runtime stdout above.

### 5.1. Explaining stdout

- `AUDIT START: submit` and `AUDIT OK: submit` appear **before** `Main` prints the return value of `submit`.
- `preview` still returns the right business value, yet produces **no** `AUDIT` line.
- `maintenance` lies in the selected namespace and carries the logging marker, yet is **explicitly excluded** by `@NoLog`.
- `ping` also carries the marker, yet is excluded by the `internal` namespace. Hence only `PONG` appears.
- `fail` throws an exception: `START` and `ERROR` appear, with **no** `OK`; calling code still catches the exact `IllegalStateException` with message `rejected`.
- Exactly **two methods are audited** in the example, each call producing two log lines, totaling four `AUDIT` lines.

Even a single audit line appearing for an excluded method or a single required audit line missing must fail the acceptance test.

## 6. Automating verification: match and no-match

### 6.1. Comparing full output

After compiling/weaving succeeds, in a POSIX shell you can run:

```bash
actual=$(java -cp \
  "build/woven:tools/aspectjrt-1.9.24.jar" \
  demo.shop.Main)

expected=$(printf '%s\n' \
  'AUDIT START: submit' \
  'AUDIT OK: submit' \
  'SUBMITTED:A-17' \
  'PREVIEW:A-17' \
  'MAINTENANCE:M-1' \
  'PONG' \
  'AUDIT START: fail' \
  'AUDIT ERROR: fail - IllegalStateException' \
  'CAUGHT:rejected')

test "$actual" = "$expected"
```

`test` exits with `0` when output matches. Full-string comparison works well for **single-threaded, deterministic-output examples**: it catches both missing logs and extra logs. In real applications, route logs to an observable sink and assert individual events via structured metadata, avoiding reliance on cross-thread interleaving order or external log formatting.

To test criteria individually:

- **Must match:** `submit` and `fail` emit the exact required event pairs.
- **Must not match due to missing annotation:** `preview` emits no events.
- **Must not match due to negative marker:** `maintenance` emits no events.
- **Must not match due to excluded package:** `InternalJobs.ping` emits no events.
- **Unchanged semantics:** return values and exceptions remain identical to running without advice.

### 6.2. Testing after packaging the artifact

Package the woven classes:

```bash
jar --create \
  --file build/aop-logging-lab.jar \
  -C build/woven .

jar --list --file build/aop-logging-lab.jar
```

Key entries must be present:

```text
demo/shop/Main.class
demo/shop/service/OrderService.class
demo/shop/service/internal/InternalJobs.class
demo/shop/aspect/AuditAspect.class
demo/shop/audit/Logged.class
demo/shop/audit/NoLog.class
```

The JAR may include a manifest and other metadata; the listing need not match the exact order above. Run **the packaged JAR itself**:

```bash
java -cp "build/aop-logging-lab.jar:tools/aspectjrt-1.9.24.jar" \
  demo.shop.Main
```

Expected stdout matches section 5.1. On Windows, the classpath separator is `;` instead of `:`. Packaging the JAR **does not bundle** the `aspectjrt` runtime inside, so you must distribute it or prepare a launcher/package carrying all dependencies.

To inspect bytecode:

```bash
javap -classpath build/aop-logging-lab.jar \
  -c -p demo.shop.service.OrderService
```

In woven methods, the compiler may insert calls to aspect/helper methods. Helper names and instruction layouts vary across versions; **do not merely grep for a fixed helper name**. Combining the weave report, inspecting the final JAR, and running the application provides stronger evidence than bytecode inspection alone.

## 7. Experimenting by toggling each pointcut condition

This is a key part of the capstone exercise: observing how the join point set expands or shrinks when changing **one condition at a time**. Each variant must be recompiled to a clean output and re-run against the acceptance matrix.

### 7.1. Removing `@annotation(Logged)`

If the pointcut selects every public method in `service` except `@NoLog` and `internal`, `preview` gets logged despite not belonging to the contract. This is an **overmatching** bug. With audit logic, there is also a risk of leaking parameters if real advice logs `args`.

### 7.2. Removing `!@annotation(NoLog)`

`maintenance` gets logged because it carries `@Logged` and lies in the positive package. This experiment proves an exclusion has real effect rather than being decorative.

### 7.3. Removing `!within(demo.shop.service.internal..*)`

`InternalJobs.ping` gets logged because the subpackage still falls under `service..*` and the method carries `@Logged`. This is essential proof for keeping internal boundaries independent of markers.

### 7.4. Restricting by method name instead of annotation

Try replacing `@annotation(Logged)` with a name pattern such as `execution(* *..*.submit*(..))` (adjust syntax for the weaver). The method name may be refactored to `confirm` while the audit requirement still applies. Without protective tests, the advice vanishes silently. A marker expresses intent better here, though it still must be governed during code changes.

### 7.5. Changing `execution` to `call`

This is not an equivalent substitution. `execution` intercepts at the woven method body; `call` intercepts at woven call sites. A call originating from an unwoven library or class will not be intercepted by `call` advice even though the target execution still runs. Only attempt this when you understand the weaving scope and pointcut designators supported by your tool.

### 7.6. Adding a new method

Add an unmarked public method to `OrderService`; verify no logging occurs. Next, add `@Logged` to the new method; verify logging occurs. Finally, add `@NoLog`; verify logging stops again. This sequence demonstrates that the **annotation and exclusion contract**, rather than accidental method names, governs the policy.

**Note:** for intentionally broken variants, the standard test suite must **fail**. That is the expected signal proving the tests catch defects—not a reason to edit “expected output” so broken variants pass.

## 8. Advanced exercises: increasing logging aspect reliability

### 8.1. Keeping sensitive data out of logs

The example prints **only the method name**. A real system may add correlation IDs, duration, status, or error codes, yet should never dump arbitrary `args`, results, tokens, or exception messages automatically. When adding fields, define a policy:

- Which fields are permitted to be logged?
- Must data be masked or redacted?
- Can logs be read by wider audiences or shipped to external services?
- Could values cause unbounded cardinality or huge payloads?

On failure, the example prints **only the exception class name** to avoid leaking messages. In real applications, choose appropriate log levels and sinks, storing detailed root causes in controlled diagnostics when needed.

### 8.2. Advice can throw exceptions

`System.out.println` is simple in the example, yet real loggers can fail due to I/O, formatting, serialization, or backpressure. If the requirement is “logging failure must not break business logic”, design explicit fail-open behavior and sink error isolation. If auditing is legally or transactionally mandatory, fail-closed may be chosen instead. **This is an application policy**, not a universal rule for all aspects.

Avoid wrapping an entire advice body in `catch (Exception ignored)` without understanding consequences: it can hide critical monitoring failures. Test logger failure scenarios to verify the intended policy.

### 8.3. The logger must not become a join point of itself

A broad pointcut like `execution(* *(..))` can match helper methods inside the aspect itself, causing recursion or log storms depending on weaving scope. In the example, the positive scope `demo.shop.service..*` already excludes `demo.shop.aspect`. In larger systems, safety rules typically restrict scope and exclude logging/metrics/tracing infrastructure whenever those classes risk falling within weaving scope.

Do not solve everything by piling on dozens of exclusions. If the negation list grows too long, revisit the positive scope and architectural boundaries.

### 8.4. Aspect state, concurrency, and event ordering

The example stores no shared state. If you add event counters or context, avoid non-thread-safe mutable fields in a singleton aspect. A multi-threaded program can interleave events, requiring correlation IDs or proper per-request context to pair START with OK/ERROR. Never treat global log line order as reliable proof for a single request.

`ThreadLocal` can help in thread-per-request models, provided cleanup and context handoff are handled; async tasks or virtual threads have their own policies. Avoid unintentionally retaining long-lived references during context propagation.

### 8.5. Around advice and `proceed`

The current requirements do not need an `around` wrapper. If switching to `around` to measure duration, code must invoke `proceed()` according to chosen semantics, preserve the return value and exceptions, and clean up context in `finally`. Using `around` and forgetting `proceed` skips the business method; calling `proceed` twice can duplicate transactions or side effects—a far worse bug than a missing log line.

### 8.6. Logging cost and dynamic pointcuts

Weaving injects code at join points, yet advice still consumes CPU, memory, and I/O. Instrumenting a getter called millions of times can incur major cost even if it prints only one line per call. Narrowing the pointcut is the fundamental optimization.

Dynamic conditions like `args` or `if()` (where supported) can add runtime checks. Prefer static type, annotation, and scope filtering whenever possible; reserve runtime conditions for genuinely data-dependent rules and measure under representative load.

## 9. Checking risks from code and build changes

### 9.1. Refactoring and markers

Rename `submit` to `confirm` while keeping `@Logged` on the new method, then re-weave and re-test. The logged name changes to `confirm` because metadata reflects the new name, yet **the decision to audit** remains governed by the marker and scope. Update test expectations intentionally for the new name while confirming the method is still selected.

Moving `submit` outside `demo.shop.service..*` stops it from matching despite `@Logged`. If the operation still requires auditing, revisit the **scope boundary** rather than silently widening the pointcut to `execution(* *(..))`.

Moving it into `demo.shop.service.internal` gives precedence to the exclusion and stops advice from running. That obeys the stated rule, though if it no longer fits business intent, update the contract and public tests.

### 9.2. Overrides and annotations

Method annotations on an interface or superclass **do not automatically** appear on overriding methods as a general Java rule. How a weaver resolves annotations at an execution join point can differ from how a reflection proxy inspects an interface. When placing markers across inheritance hierarchies, test the **actual executing method** rather than looking only at interface metadata.

### 9.3. Build artifacts

A project may hold multiple class directories: plain classes, woven classes, test classes, and release JARs. If the compiler reports successful weaving yet packaging grabs plain classes by mistake, logs vanish in deployment. Always run a smoke test against **the final artifact**. If using load-time weaving, verify agent configuration and when class loaders define classes; do not infer LTW behavior automatically from CTW results.

### 9.4. Tracking the matched set

Maintain a concise “join point inventory”, for example:

```text
MUST MATCH:
  demo.shop.service.OrderService.submit(String)
  demo.shop.service.OrderService.fail()

MUST NOT MATCH:
  demo.shop.service.OrderService.preview(String)
  demo.shop.service.OrderService.maintenance(String)
  demo.shop.service.internal.InternalJobs.ping()
```

When a PR changes the matched set, reviewers must see why: new business operation, new marker, or scope change? Counting join points alone is insufficient—one missing point and one accidental match can cancel out in total count while both are bugs.

## 10. Final evaluation assignment

Learners should submit independently:

1. Source files containing the aspect with a named pointcut and complete inclusion/exclusion conditions.
2. Compile/weave command, JDK and weaver versions, plus the weave report proving selected join points.
3. Woven artifact or reproducible build steps, together with runtime execution command.
4. Must-match and must-not-match test results matching table 2.1.
5. An experiment intentionally removing `@NoLog` or the package exclusion, demonstrating that tests fail due to overmatching.
6. Explanation of the impact of renaming a method, moving packages, or switching to a proxy instead of method-execution weaving.
7. A production logging proposal that avoids exposing sensitive data and preserves business semantics.

### 10.1. Grading criteria

| Criterion | Points | Passing condition |
|---|---:|---|
| Scope analysis | 20 | Clearly explains inclusion/exclusion and covers all cases |
| Correct pointcut | 20 | Matches exact method set without relying on global wildcards |
| Correct advice flow | 20 | Accurate START/OK/ERROR; return value and exceptions preserved |
| Positive/negative tests | 20 | Tests detect both missing logs and extra logs |
| Build and packaging | 10 | Weaves cleanly; runs from woven artifact with full runtime |
| Risk explanation | 10 | Covers refactoring, log security, performance, recursion, and AOP limits |

**Passing** requires tests on the woven artifact to produce the exact output in section 5 and clear explanations for every exclusion clause. Points serve for self-assessment rather than replacing technical verification.

## 11. Common mistakes in solutions

**Mistake: writing only `execution(* demo.shop..*.*(..))`.** The pointcut selects read-only operations and technical code alike. Fix by adding service boundaries, audited markers, and intentional exclusions.

**Mistake: using `@Logged` but omitting `@NoLog`.** A method carrying both markers still gets logged; the exclusion must actually exist in the pointcut and be tested.

**Mistake: writing `!within(demo.shop.service.internal.*)` and assuming all subpackages are excluded.** AspectJ type/package patterns require exact understanding; use `..*` for hierarchical namespaces and verify with a deeper test class.

**Mistake: using method name as the sole business contract.** `submit*(..)` can overmatch new methods or silently break after refactoring. Markers and stable boundaries plus tests make intent explicit.

**Mistake: observing only the START line.** If after-returning/after-throwing logic is wrong or exceptions are swallowed, tests could still appear to pass. Assert OK/ERROR and business outcomes too.

**Mistake: invoking the target again inside advice.** Before/after logging never needs to re-call the target method; duplicate calls cause duplicate side effects and events.

**Mistake: assuming `javac` compiles `.aj`.** `.aj` is AspectJ syntax; use the matching compiler or supported tooling, and keep runtime dependencies at execution time.

**Mistake: testing only the class directory while shipping a different JAR.** Package from the woven output and smoke-test the actual release artifact.

**Mistake: comparing log lines from multiple threads by absolute global order.** Interleaving across threads is normal; use correlation/context and assert event sets per business unit.

**Mistake: logging all args/results for convenience.** Data may be sensitive, huge, or hard to serialize. Log only explicitly permitted, structured fields.

## 12. Pre-completion checklist

- [ ] Can state clearly in plain words which operations require logging and which do not.
- [ ] Named pointcut; readable positive scope; `@Logged` used consistently.
- [ ] `@NoLog` and `service.internal..*` are genuinely excluded, not merely described in comments.
- [ ] Advice never intercepts its own logging code and never re-invokes the target.
- [ ] Results of `submit`, `preview`, `maintenance`, and `ping` are all correct.
- [ ] `fail` emits ERROR and propagates the exception to the caller; no false OK.
- [ ] Tests prove **all 4 distinct cases: selected, missing marker, negative marker, excluded package**, plus the exception path.
- [ ] Weave report is correct; code runs from woven classes/JAR.
- [ ] Scenario intentionally loosening the pointcut causes tests to fail on overmatch.
- [ ] Plan exists for method/package renames, annotations, and build environments.
- [ ] No sensitive data is logged; runtime overhead and concurrency are considered.

**Closing takeaway:** a correct logging aspect is judged not by “whether it emits logs”, but by **the exact join point set selected, the exact set excluded, and unchanged business semantics**. State the selection policy first, express it in a reviewable pointcut, and verify with both positive and negative tests on the actual runnable artifact.