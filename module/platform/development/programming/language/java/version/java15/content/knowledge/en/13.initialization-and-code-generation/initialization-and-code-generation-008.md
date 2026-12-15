# Java 15 — Boundary Between External Data and Executable Code in Runtime Initialization and Code Generation

## 1. Core Problem: Data Must Not Automatically Turn into Execution Privileges

In Java, **external data** such as HTTP requests, customer-supplied configuration, uploaded files, database contents, user-defined expressions, or output from another service **does not automatically become trusted**. When an application turns such data into **classfile bytes**, source code to compile, a script, or a call with privilege to access resources, it crosses the **boundary from data to executable code**.

Since Java 15, `MethodHandles.Lookup.defineHiddenClass(...)` lets the runtime define a **hidden class** from bytecode. This feature is very useful for frameworks generating adapters, lambda implementations, rule engines, and short-lived internal code. However, **Hidden Classes are not a sandbox**: “hidden” only describes properties of class naming/linking identity and lifecycle; it **does not restrict** the actions bytecode can perform inside the Java process.

### Lesson Objectives

- Identify precisely when **untrusted data** enters components capable of **generating or executing code**.
- Distinguish the roles of **parser**, **validator**, checked command/AST model, **trusted code generator**, privileged `Lookup`, and executed code.
- Enforce **allowlists** and input limits **before generating any classfile**; never concatenate raw data into arbitrary Java source or bytecode.
- Understand why a bytecode verifier, hidden class, Java module, or `Lookup` does not replace an **execution isolation boundary**.
- Write and run an example using an **application-owned template classfile**, passing validated data through a constructor and rejecting unsupported commands.
- Design proper isolation if you truly must run code **controlled by external parties**, based on OS processes/resources/privileges rather than the obsolete Security Manager mechanism.

This lesson teaches knowledge still applicable to Java 17+ and modern JDKs. Hidden Classes were standardized in Java 15 under **JEP 371**; examples use modern `record` and `Stream` features where appropriate, with no preview features.

## 2. Boundary Diagram: Where Data Can Become Code

~~~text
Untrusted                                      Trusted / Controlled
+-------------------+
| HTTP / file / DB  |     boundary #1
| config / plugin   | ------------------------+
+-------------------+                         |
                                              v
                                  +---------------------------+
                                  | Check size / encoding     |
                                  | Parse syntax strictly     |
                                  | Validate allowlist &      |
                                  | requester authorization   |
                                  +---------------------------+
                                              |
                                              v
                                  +---------------------------+
                                  | Typed AST / command       |
                                  | no raw source remains     |
                                  +---------------------------+
                                              |
                                 boundary #2: execution decision
                                              |
                        +---------------------+------------------+
                        |                                        |
                        v                                        v
             Quota-bounded interpreter               Trusted generator
             allowed operations only                 with valid classfile
                        |                                        |
                        v                                        v
              Business result                        Lookup.defineHiddenClass
                                                                 |
                                                                 v
                                                      Instance / MethodHandle
                                                                 |
                                                                 v
                                                 JVM executes with process rights
~~~

**Two key takeaways:**

1. **Do not trust input merely because it is authenticated.** A logged-in account, a file stored in an internal database, or an AI model response can still contain malformed data, oversized payloads, or attempts to alter control flow. Identity authentication and **operation-specific authorization** are separate checks.
2. **The fact that “a parser read the string” does not mean the string is authorized to execute.** The parser must produce a typed structure from a finite set of operations; the validator and authorization layer must decide whether each operation is permitted; the executor must perform only the defined operations.

If input can supply **arbitrary classfile bytes** or arbitrary Java source, the protective boundary shown above is already broken: the sender can dictate bytecode behavior, not just parameter data.

## 3. Trust Concepts in a Java Code-Generation Runtime

| Component | Can receive external data? | Allowed to dictate execution behavior? | Principle |
| --- | --- | --- | --- |
| HTTP body / JSON / config / uploaded file | Yes | No | Untrusted by default; limit size and privileges |
| Parser | Yes | No | Convert strictly validated syntax into constrained data types; reject unknown syntax |
| Validated AST or command | Yes, in parsed form | Only within allowlist | Do not keep raw source to re-run as code |
| Application code generator | Accepts only validated models | Yes, following trusted templates | Never turn free-form strings into arbitrary classes/methods |
| Full-privilege `MethodHandles.Lookup` | Should never be handed externally | **Capable of creating handles/defining classes** | Treat as a privileged *capability* |
| `defineHiddenClass(byte[], ...)` | Receives classfile bytes | Creates an executable class | Not an API for evaluating business safety of bytecode |
| Returned instance / `MethodHandle` | Can accept business parameters | Within the granted contract | Expose only necessary interfaces/handles, not over-privileged `Lookup` |
| Isolated OS process or container | Only when designed to run untrusted code | Yes, under quotas | An isolation layer outside the JVM; still requires hardening |

### 3.1. “Valid Bytecode” Differs from “Permitted Behavior”

The JVM verifier enforces many format and type-safety requirements on classfiles, such as stack maps and bytecode access rules. It **cannot** decide whether a program should read private data, spawn processes, open network connections, or loop indefinitely.

**Technically valid bytecode** can still carry dangerous behavior within the current process context. `Lookup.defineHiddenClass(...)` does not turn that byte source into “compute-only” or “no I/O”.

### 3.2. “Not Discoverable by Name” Differs from “Unprivileged”

A hidden class has no binary name for other code to look up via `Class.forName(...)`, yet it is still a **real Java class**: it has constructors, fields, methods, and a static initializer, and can invoke any Java API permitted within the process. Once code is granted the ability to execute, hiddenness **is neither a privilege boundary nor a sandbox**.

### 3.3. Data Sources Warranting the Same Skepticism

Strings that “look like code” are not the only danger. Paths to scrutinize include:

- Class/method names supplied by requests and passed into reflection or `Lookup.findStatic(...)`;
- A “rule” string concatenated directly into source code or a classfile fragment;
- `.class` files, JARs, or plugins uploaded by users;
- SQL expressions, shell commands, or file/path names used internally by execution code;
- Input converted into objects carrying callbacks, class loaders, or privileged method handles;
- Negative values, huge numbers, deeply nested expressions, or always-true loops leading to **CPU, memory, or metaspace exhaustion**.

You need a concrete threat model: **who sends it**, **what they can send**, **which step interprets the data**, **which APIs can be called**, **which resources can be affected**, and **at which layer failures occur**.

## 4. Design Direction: Turn Input into Typed Commands, Not Arbitrary Code

A clean design for many rule engines is to define a **small DSL** (*domain-specific language*) with an explicit grammar. For example, permitting exactly two commands:

~~~text
ADD:<integer from 0 to 100>
MUL:<integer from 0 to 100>
~~~

Here `<...>` in the grammar is descriptive notation, not Java code. Valid strings include `ADD:7` and `MUL:3`. Strings such as `EXEC:99`, `ADD:7;X`, and `ADD:999` must be **rejected** — they fall outside the grammar and limits.

Safe workflow within this lesson's scope:

1. **Limit input:** maximum length, encoding, and number of requests/operations.
2. **Parse the full grammar strictly:** do not match a prefix and ignore trailing data; never silently accept suffixes.
3. **Map to finite data types:** operation codes are only `ADD` or `MUL`; operands are `int` within the allowed range.
4. **Authorize:** is the caller actually allowed to perform this operation, and does it belong to the right tenant/user?
5. **Use trusted implementations or template bytecode:** input data only becomes **arguments to constructors/methods**, never supplying classfile `byte[]` arrays.
6. **Limit runtime resources:** compute quotas, iteration limits, and timeouts at the appropriate layer; handle overflow with intentional rules.
7. **Return results via a known interface:** never hand a full-privilege `Lookup` or unnecessary infrastructure objects to external code.

A small grammar **eliminates the ability to express undefined operations**. However, a parser/validator does not replace authorization and does not prevent every form of DoS; the system must also enforce resource limits.

## 5. Runnable Java 17+ Program: Validated Data, Trusted Template Bytecode

The following example uses the real Hidden Class API to illustrate the boundary. **It never takes bytecode from users**: the classfile is read from a nested class compiled by the application itself. Users can only select two operations and an operand within a small range.

Save the complete program as **`SafeBoundaryDemo.java`**:

~~~java
import java.io.InputStream;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.function.IntUnaryOperator;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class SafeBoundaryDemo {
    private static final Pattern GRAMMAR =
            Pattern.compile("(ADD|MUL):([0-9]{1,3})");

    public static final class TrustedTemplate implements IntUnaryOperator {
        private final int mode;
        private final int operand;

        private TrustedTemplate(int mode, int operand) {
            if (mode != 0 && mode != 1) {
                throw new IllegalArgumentException("Invalid mode");
            }
            this.mode = mode;
            this.operand = operand;
        }

        @Override
        public int applyAsInt(int value) {
            return mode == 0
                    ? Math.addExact(value, operand)
                    : Math.multiplyExact(value, operand);
        }
    }

    private record Command(int mode, int operand) {}

    private static Command parse(String input) {
        if (input == null || input.length() > 7) {
            throw new IllegalArgumentException("Input length");
        }
        Matcher matcher = GRAMMAR.matcher(input);
        if (!matcher.matches()) {
            throw new IllegalArgumentException("Unsupported syntax");
        }
        int operand = Integer.parseInt(matcher.group(2));
        if (operand > 100) {
            throw new IllegalArgumentException("Operand limit");
        }
        int mode = matcher.group(1).equals("ADD") ? 0 : 1;
        return new Command(mode, operand);
    }

    private static IntUnaryOperator createFromTrustedTemplate(
            Command command) throws Throwable {
        byte[] bytes;
        try (InputStream in = SafeBoundaryDemo.class
                .getResourceAsStream(
                        "SafeBoundaryDemo$TrustedTemplate.class")) {
            if (in == null) {
                throw new IllegalStateException("Missing trusted classfile");
            }
            bytes = in.readAllBytes();
        }

        MethodHandles.Lookup generated =
                MethodHandles.lookup().defineHiddenClass(bytes, false);
        Class<?> type = generated.lookupClass();
        MethodHandle constructor = generated.findConstructor(
                type,
                MethodType.methodType(
                        void.class, int.class, int.class));
        return (IntUnaryOperator) constructor.invoke(
                command.mode(), command.operand());
    }

    public static void main(String[] args) throws Throwable {
        for (String input : new String[] {
                "ADD:7", "MUL:3", "EXEC:99", "ADD:7;X", "ADD:999"
        }) {
            try {
                Command command = parse(input);
                IntUnaryOperator operation =
                        createFromTrustedTemplate(command);
                System.out.println(input + " -> " +
                        operation.applyAsInt(5));
            } catch (IllegalArgumentException rejected) {
                System.out.println(input + " -> rejected");
            }
        }
    }
}
~~~

Compile and run **in the directory containing the source file**:

~~~bash
javac --release 17 -Xlint:all SafeBoundaryDemo.java
java SafeBoundaryDemo
~~~

**Verified stdout:**

~~~text
ADD:7 -> 12
MUL:3 -> 15
EXEC:99 -> rejected
ADD:7;X -> rejected
ADD:999 -> rejected
~~~

### 5.1. Analyzing the Demo's Protective Boundary

- `GRAMMAR` accepts only full strings matching `(ADD|MUL):([0-9]{1,3})`. Because `matcher.matches()` requires matching the entire input, `ADD:7;X` is not silently interpreted as `ADD:7`.
- Checking `input.length() > 7` rejects oversized input before running regex; real applications must enforce size limits **at the request-reading layer** before allocating huge strings, not only inside the parser.
- `Integer.parseInt` turns digits into `int`; `operand > 100` enforces the business limit. Characters outside the grammar never become Java source, class names, or method names.
- `record Command(int mode, int operand)` holds **typed data**; input can no longer alter bytecode.
- `SafeBoundaryDemo$TrustedTemplate.class` is an **application-packaged classfile**, not a file clients can upload. `defineHiddenClass` uses only this bytecode.
- `generated.findConstructor(...)` constructs an instance from the **returned Lookup of the hidden class**; client values enter only as the two constructor arguments.
- `IntUnaryOperator` is a contract known to the application beforehand. External code does not need to know the hidden class's name.
- `Math.addExact` and `Math.multiplyExact` throw `ArithmeticException` on integer overflow instead of wrapping silently. In the demo, test inputs do not overflow.
- Invalid strings are rejected before `createFromTrustedTemplate` runs.

**Protective boundary of the example:** users cannot trigger creation of a class with arbitrary bytecode via `"ADD:7"`. However, if `TrustedTemplate.class` in the deployment package were replaced, or the parser were changed to load a user-specified class file, the security assumption would change. Artifact integrity checks and deployment controls remain necessary.

### 5.2. Do Not Confuse an Illustrative Example with Production Architecture

The demo intentionally calls `defineHiddenClass` on every valid command so learners can see the API. **This is not an optimal pattern for high-request systems.** For two fixed operations, it is simpler to call `Math.addExact`/`Math.multiplyExact` directly or use an enum-based interpreter. There is no default performance reason to create a hidden class per request.

When a framework genuinely needs code generation, cache **factories/handles** by a normalized configuration key with bounded size and expiration policies. Continuously generating classes can pressure class metadata/metaspace even if each instance is tiny.

### 5.3. Details to Check Before Moving to Production

- `record` became a standard language feature in Java 16, so this example uses `--release 17`. The `defineHiddenClass` API has existed since Java 15; no preview features are needed.
- In the example, inputs are at most seven characters with finite operations. For complex grammars, use a proper parser and avoid regexes prone to catastrophic backtracking or deeply nested recursive input.
- Never return raw internal exceptions or stack traces to clients; log under control, return contract-compliant errors, and avoid leaking secrets.
- If `createFromTrustedTemplate` encounters a classfile, `Lookup`, or method handle failure, that is an **implementation/internal error**; do not label it “invalid request” and hide the root cause.
- `catch (IllegalArgumentException)` in the demo serves simple input examples. Real systems should separate **parse/validation errors**, **authorization errors**, **execution errors**, and **infrastructure errors**, avoiding overly broad catches.
- Never use request data to decide arbitrary class names, packages, modules, or method names in `Lookup` calls. When dynamic routing is required, resolve through a finite registered/authorized registry.

## 6. `MethodHandles.Lookup` Is a Capability, Not a Harmless Utility

A `Lookup` created by `MethodHandles.lookup()` inside a trusted class can carry **permission to create method handles** for non-public members, and `defineHiddenClass(...)` requires **full privilege access**. Handing that `Lookup` object to untrusted code or plugins can **grant capabilities** the recipient must not possess.

Here is the crucial distinction:

| Value exposed externally | Capability granted | Where to be cautious? |
| --- | --- | --- |
| A validated `int` or `String` | Data | Limit size, content, and business permissions |
| `IntUnaryOperator` or a narrow interface | Behavior through a defined API | Implementations can still have side effects; audit the contract |
| A selected `MethodHandle` | Ability to invoke one specific member | The handle itself is a capability; do not hand out sensitive handles by mistake |
| Full-privilege `Lookup` | Ability to **create handles** for accessible members | Do not pass to untrusted code; control privileges and modules |
| Untrusted classfile `byte[]` passed to `defineHiddenClass` | Ability to introduce new code into the JVM | **Must not be treated as safe solely due to the verifier or hidden name** |

When an API must provide behavior to another component, choose the **minimal interface** or pre-selected handle; never expose an entire `Lookup` if the recipient does not need to mint handles.

### 6.1. Runnable Example: Reducing Lookup Privileges with `dropLookupMode`

Save the file **`LookupCapabilityDemo.java`**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class LookupCapabilityDemo {
    private static final class Secret {
        private static String value() {
            return "internal";
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup trusted = MethodHandles.lookup();
        MethodHandles.Lookup limited =
                trusted.dropLookupMode(MethodHandles.Lookup.PRIVATE);

        System.out.println("trustedFull=" +
                trusted.hasFullPrivilegeAccess());
        System.out.println("limitedFull=" +
                limited.hasFullPrivilegeAccess());

        try {
            limited.findStatic(
                    Secret.class,
                    "value",
                    MethodType.methodType(String.class));
            System.out.println("limitedPrivateAccess=true");
        } catch (IllegalAccessException denied) {
            System.out.println("limitedPrivateAccess=false");
        }

        MethodHandle method = trusted.findStatic(
                Secret.class,
                "value",
                MethodType.methodType(String.class));
        System.out.println("trustedValue=" +
                (String) method.invokeExact());
    }
}
~~~

~~~bash
javac --release 17 -Xlint:all LookupCapabilityDemo.java
java LookupCapabilityDemo
~~~

**Verified stdout:**

~~~text
trustedFull=true
limitedFull=false
limitedPrivateAccess=false
trustedValue=internal
~~~

**Explanation:** `trusted` is a lookup created inside `LookupCapabilityDemo`, sharing a nest with `Secret`, so it can create a handle to the private method. `dropLookupMode(PRIVATE)` produces a **new lookup with reduced privileges**; `limited` cannot create a handle to `Secret.value()`, while `trusted` remains unchanged.

**Limitation of this technique:** dropping modes on a `Lookup` **does not sandbox the entire JVM**. If the recipient already holds privileged handles, sensitive objects, OS permissions, or other call paths, dropping modes on one lookup does not revoke those capabilities. Do not treat `dropLookupMode` as a guarantee that untrusted code can run safely in the same process.

### 6.2. Nest and Module Boundaries

In the Java Module System, `Lookup` privileges are governed by class, package, module, and the corresponding read/open permissions. `MethodHandles.privateLookupIn(...)` can create an appropriate lookup for a target class when permission conditions are met; broadly opening packages so external runtimes can access private members is not a security solution.

For hidden classes, `ClassOption.NESTMATE` allows the defined class to join the lookup class's nest, gaining private access under nest rules. Use it only when the generator **truly needs** that privilege. Adding `NESTMATE` just to “make any bytecode run” is the wrong design direction; it **expands access within the nest** rather than confining code.

## 7. What Hidden Classes Do Not Protect Against

**No OS-level isolation.** A hidden class runs inside the **same JVM process**, normally with the same OS user, environment, file descriptors, network access, and resources granted to that process. If bytecode has access to call an API, it can produce the corresponding side effects. A hidden name or unloadability does not strip I/O privileges.

**No distinction of “malicious code” from classfile format.** The verifier checks bytecode validity and JVM rules, not a business policy on permitted behavior. Valid classes can still spin CPU loops, retain memory, spawn threads, or read data.

**No prevention of static initializer side effects.** With `defineHiddenClass(bytes, true)`, the JVM can execute `<clinit>` during class initialization. With `false`, a subsequent active use still initializes it. Never define/initialize untrusted classfiles hoping for a chance to “check safety afterward”.

**Cannot turn arbitrary classfiles into “data only”.** A `byte[]` passed to `defineHiddenClass` is **code input**, not a harmless data blob just because it is a byte array. The boundary must be enforced **before the API**.

**Does not replace input validation and business authorization.** Even when bytecode comes from an application template, data can make tasks run too long, access the wrong tenant, target the wrong resource, or consume memory. Request authorization, resource limits, and input validation remain the architecture's responsibility.

**Does not guarantee timely class unloading.** By default, a hidden class can unload independently of its defining loader once no strong references keep it alive, yet the GC decides when. Generating too much dynamic code can still pressure class metadata.

## 8. The Java Security Manager Is Not a Modern Protection Mechanism

Older Java tutorials sometimes suggest `SecurityManager`, `Policy`, or `AccessController` to run untrusted JARs/classfiles inside the same JVM with “restricted” permissions. **Do not adopt this as a new solution**:

- Security Manager was deprecated for removal in **Java 17 (JEP 411)**.
- Since **JDK 24 (JEP 486)**, Security Manager is **permanently disabled** and cannot be re-enabled at startup or installed at runtime to isolate plugins.
- Legacy APIs may remain in some releases for source/binary compatibility, yet they are no longer a supported sandboxing mechanism for modern architectures.

Because this lesson retains only currently applicable knowledge, it **does not** provide Security Manager configuration examples as a defense. Execution boundaries for untrusted code must be designed at the **process/OS/deployment layer**, paired with privilege and resource restrictions.

Official sources: [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) and [Oracle JDK 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html).

## 9. When You Truly Must Run Externally Controlled Code

Some product requirements let users write **general-purpose Java code, JARs, bytecode, or plugins**. In those cases, an allowlist DSL parser as in Section 4 is no longer sufficient because **users are permitted to define new behavior**. You should not load and execute those artifacts directly inside the same JVM holding secrets, database connections, and business systems.

Common risk-reducing architecture:

~~~text
               MAIN SERVER (trusted)
             +--------------------------+
             | AuthN / AuthZ            |
             | Quotas & input checks    |
             | Job queue with unique id |
             +--------------------------+
                         |
                         | Dispatch minimal job;
                         | pass no secrets
                         v
              ISOLATED WORKER / PROCESS
             +--------------------------+
             | Dedicated OS identity    |
             | Minimal filesystem       |
             | Network restricted       |
             | CPU / RAM / IO limits    |
             | Deadline & job quota     |
             | Audit & cleanup          |
             +--------------------------+
                         |
                         | Return validated result
                         v
               MAIN SERVER (trusted)
~~~

### 9.1. Coordinated Safeguards

- **Separate processes or execution environments:** never let customer code run in the same address space as the main server if protection against malicious code is required.
- **Reduce OS privileges:** dedicated OS accounts/file permissions; never run under an identity allowed to read secrets, database credentials, or server signing keys.
- **Resource limits:** CPU, RAM, process/thread count, file size, output size, and concurrent job limits; ensure tasks are terminated when exceeding budgets.
- **Network restrictions:** deny outbound connections by default if unnecessary; allow only explicitly authorized destinations.
- **Minimal input environment:** do not mount sensitive directories or pass environment variables containing secrets; use dedicated temporary directories cleaned up afterward.
- **Execution deadlines:** enforce timeouts at the **process supervisor layer** capable of killing the worker when needed. Do not rely solely on `Future.cancel(true)` or interrupting a Java thread to stop uncooperative code.
- **Schema-based communication:** pass jobs via structured data protocols; never deserialize arbitrary client objects assuming deserialization is safe.
- **Monitoring and cleanup:** log with job IDs, rate-limit, isolate failures, scrub workers, and carefully evaluate worker reuse when running untrusted code.

**Note:** containers, VMs, or namespaces are only as secure as their configuration and actual threat model. No single flag makes execution “absolutely safe”. Isolation, OS permissions, runtime patching, and input validation must work together.

### 9.2. Compiling Is Not Executing, Yet Still Carries Risk

If users upload Java source and the server **compiles** it, that is not necessarily **running `main`** on user code. Nevertheless, the compiler pipeline, plugins, annotation processors, file handling, and classpath can still create attack surfaces, exhaust resources, or trigger code execution during an uncontrolled build.

When handling untrusted source, run the **compilation step** inside a constrained execution environment with a carefully scoped classpath and toolchain. Do not combine “compile” and “run” under the main service's privileges assuming risk only starts at `java`.

## 10. Concrete Defense Layers for Input and Code Generation

### 10.1. Input Validation: Unambiguous, Early, and Fail-Closed

Criteria to specify clearly:

| Check | Practical example | Failure if omitted |
| --- | --- | --- |
| Size / length | Limit request body, strings, AST node counts | Memory/CPU exhaustion before validation runs |
| Encoding / canonicalization | UTF-8, defined Unicode/case rules | Multiple encodings of the “same” command, logic bypass |
| Closed grammar | `ADD` or `MUL`, full-string match | Appended suffixes or unexpected statements |
| Value / range | Operand `0..100` | Business limits exceeded |
| Operation authorization | Which operations are permitted for this tenant? | Authenticated user acts beyond privileges |
| Structural bounds | AST depth/length, step count | Stack exhaustion, loops, DoS |
| Runtime limits | CPU/time/memory/output/metaspace | Resource exhaustion once code runs |
| Error handling | Separate client errors from internal errors | Stack trace leakage, masked infrastructure failures |

**Fail closed** means unrecognized syntax must **be rejected**, rather than guessing a fallback or trying to run the remainder of the string. In the demo, `EXEC:99` and `ADD:7;X` must never be coerced into another operation.

**Do not treat escaping as a silver bullet.** Context-aware escaping helps in HTML, SQL, and specific sinks, yet it does not turn arbitrary Java bytecode into a finite DSL. Securing code generation must begin by **constraining the expressive power of inputs** and enforcing permission policies.

### 10.2. Bounding the Number of Generated Classes

Even when every classfile comes from a trusted generator, input can cause **cardinality explosion**: each combination of parameters produces a new class. This increases class-loading time, heap usage, JIT compilation cost, and metaspace consumption.

For example, when handling only `ADD:n` and `MUL:n`, you do not need a separate class per request; passing `n` into a field of a selected instance avoids generating bytecode from external values. Real systems should consider:

- Caches with bounded size and explicit lifetime keyed by **code template**, not every runtime value.
- Reusing a single instance/factory when only parameters vary.
- Per-tenant/per-job caps on generated class counts.
- Monitoring class loads/unloads, metaspace, and latency under stress tests.
- Never letting input specify unbounded class or method names to create endless dynamic definitions.

### 10.3. Numeric Values and Overflow Errors

`Math.addExact`/`Math.multiplyExact` detect `int` overflow and throw `ArithmeticException`. However, **overflow detection is not a runtime execution bound**. If a DSL allows loops, recursion, or expensive calculations, step counts and total resources must be bounded separately.

When handling large numbers, decide explicitly whether to use `long`, `BigInteger`, or magnitude caps. Do not automatically allow arbitrary precision on unbounded data because that can escalate CPU and memory costs.

### 10.4. Output Can Also Be a Danger Point

Results returned by generated code are not automatically safe merely because the JVM computed them. Validate types, sizes, formats, and permissions before:

- Writing to a database with server privileges;
- Returning output to other users;
- Using output as a file path or resource name;
- Passing output into shell commands, SQL, HTML, or another interpreter.

The data-to-code boundary can **recur multiple times**: output that looks like ordinary data can become dangerous input at the next stage.

## 11. Flawed Design Scenarios and How to Fix Them

**Scenario A — “Input is Java source; let's just interpolate it into a template and compile.”**  
Risk: external strings can alter program structure. Fix: if only a few operations are needed, parse into an allowlisted AST/enum and pass parameters to trusted implementations. If arbitrary Java source must run, use an isolated, resource-limited execution worker.

**Scenario B — “Bytecode from the request passed the JVM verifier, so it's safe.”**  
Risk: the verifier does not evaluate permission policies, I/O, loops, or business intent. Fix: never load request-supplied bytecode into a trusted JVM; control artifact origin or isolate execution.

**Scenario C — “Use a hidden class so nobody can find the malicious code.”**  
Risk: a hidden name does not strip execution privileges and can make debugging harder. Fix: treat hidden classes as an internal implementation mechanism, not a sandbox or security-by-obscurity measure.

**Scenario D — “Give the plugin a full `Lookup` so it can create whatever handles it needs.”**  
Risk: the plugin gains access to members the framework did not intend. Fix: expose an interface or pre-selected, vetted method handles; isolate untrusted plugins in a separate environment. `dropLookupMode` can restrict **one capability**, not protect the whole process.

**Scenario E — “Setting `initialize=false` eliminates side effects.”**  
Risk: the static initializer will run when the class is actively used under Java rules; code inside methods also has side effects. Fix: do not define untrusted bytecode in the process; understand define/link/init/invoke across the entire lifecycle.

**Scenario F — “Having a Security Manager solves everything.”**  
Risk: from JDK 24 onward, Security Manager cannot be used as a sandbox. Fix: design process isolation, least privilege, and quotas per JEP 486.

**Scenario G — “Create a new hidden class on every request and let GC handle the rest.”**  
Risk: metadata and caches can accumulate, and the JVM does not guarantee when unloading occurs. Fix: reuse fixed templates, use bounded caches, instrument class loading/metaspace, and avoid `STRONG` for short-lived classes.

**Scenario H — “We checked the role, so we don't need to check the tenant.”**  
Risk: an authenticated user with a valid role can still touch another tenant's resources. Fix: bind authorization to **operation, resource, and ownership**; parsed data must never bypass business authorization.

**Scenario I — “Thread interrupts are an absolute timeout.”**  
Risk: uncooperative code may not terminate on interrupt. Fix: for untrusted code, monitor at the process level so workers can be killed and OS resources capped.

## 12. Review Checklist for Code Generating Classes from External Data

- [ ] Input sources are marked **untrusted**, including data from authenticated accounts.
- [ ] Body size, string lengths, command counts, AST node counts, and depth are bounded right at ingestion.
- [ ] Parser uses a complete grammar, matches the full input, and rejects unknown operations/suffixes.
- [ ] After parsing, data stays as a typed command/AST; raw source strings are never passed to a compiler/evaluator as free-form code.
- [ ] Authorization checks cover both the operation **and** the resource/tenant.
- [ ] Generator uses trusted templates/bytecode; arbitrary classfile bytes or class names from clients are never accepted.
- [ ] Privileged `MethodHandles.Lookup` instances remain inside trusted components; external callers receive only minimal interfaces/handles.
- [ ] `NESTMATE`/module opens are never enabled merely to bypass access checks.
- [ ] Side effects from `<clinit>`, constructors, and methods are accounted for in the threat model.
- [ ] Appropriate work quotas, class-count caps, timeouts, and resource limits are enforced.
- [ ] Cases that genuinely run external code use process/OS boundaries and least privilege, not Security Manager.
- [ ] Stack traces and secrets are never leaked through validation errors; logs include request/job IDs and protect sensitive data.
- [ ] Tests cover valid inputs, boundary values, nulls, oversized inputs, syntax injection, overflow, and high request counts.
- [ ] Metaspace/class loading, CPU, memory, and execution time are monitored to detect DoS.

## 13. Self-Check Exercises

**Question 1.** Why is `defineHiddenClass(userBytes, true)` unsafe even though the class has a hidden name?  
**Answer:** Because user-supplied bytecode is still executable code inside the JVM, not sandboxed by Hidden Classes; hidden names and the verifier do not restrict I/O, CPU usage, or privileges.

**Question 2.** If a product only supports `ADD:n` and `MUL:n`, should users be allowed to submit Java source?  
**Answer:** No. Parse a finite grammar into typed commands, validate limits, and use a trusted implementation.

**Question 3.** Why is `ADD:7;X` rejected in the example?  
**Answer:** `Matcher.matches()` requires matching **the entire input** against the grammar, so trailing suffixes outside the pattern are rejected.

**Question 4.** What component decides which operations are allowed for the current tenant?  
**Answer:** The service's business authorization layer; the parser only checks syntax and range and does not replace operation authorization.

**Question 5.** Should a full-privilege `Lookup` be shared like ordinary string data?  
**Answer:** No. It is a capability able to mint method handles and define classes within its access context; keep it within trusted components that truly need it, preferring minimal interfaces/handles.

**Question 6.** Does `dropLookupMode(PRIVATE)` create a sandbox for a plugin?  
**Answer:** No. It only restricts a new `Lookup` instance; it does not revoke OS permissions, existing handles, or other execution paths.

**Question 7.** Why does `initialize=false` not mean “the bytecode will not execute”?  
**Answer:** The class can still be initialized later on active use, and methods/constructors can execute side-effecting behavior.

**Question 8.** Is the Security Manager still a supported sandboxing architecture starting in JDK 24?  
**Answer:** No. JEP 486 permanently disabled the Security Manager; process/privilege/resource isolation mechanisms are needed instead.

**Question 9.** In the demo, where does the bytecode come from? Can users pick an arbitrary classfile?  
**Answer:** From the `TrustedTemplate` classfile compiled and packaged by the application itself; users only choose an operation and validated operand.

**Question 10.** If there are only two operations, should production create a new hidden class for every request?  
**Answer:** Usually no. Use an interpreter/regular class, or reuse factories; repeatedly generating classes adds class metadata and runtime overhead.

## 14. Authoritative References Still Applicable

- [OpenJDK JEP 371 — Hidden Classes](https://openjdk.org/jeps/371): goals of Hidden Classes, non-discoverability by name, lifecycle, and code-generation use cases.
- [Oracle Java SE 26 — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `Lookup` privileges, `defineHiddenClass(...)`, `dropLookupMode(...)`, method handles, and package/module restrictions.
- [Oracle Java SE 26 — `MethodHandles`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()` as a capability and guidance on sharing privileges with trusted code.
- [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): JDK 24 decision permanently disabling the Security Manager.
- [Oracle JDK 24 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): changed behavior and why it is not used for new sandbox designs.
- [Oracle Java SE 26 — `Math.addExact`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): intentional overflow detection when arithmetic operations are permitted.