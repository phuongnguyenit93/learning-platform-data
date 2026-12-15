# Self-Assessment on Choosing Standard, Preview, Incubator, and Experimental Features

## 1. Self-Assessment Objective

This is an integrated practice exercise from the **Java 24 Integrated Practice** chapter, part of module `JAVA_VERSION_JAVA24`. The focus is not memorizing dozens of JEP numbers, but **selecting the right feature for a technical requirement, identifying compatibility commitments, knowing compile/runtime flags, and designing verification tests** before adopting features in real applications.

After completing this lesson, you should be able to answer on your own:

- Is a given feature **Java SE final/standard**, **JDK/HotSpot product**, **preview**, **incubating module**, or **experimental** on **that exact JDK version**?
- Does it require `--enable-preview`, `--add-modules`, `-XX:+UnlockExperimentalVMOptions`, or no special flags at all?
- Can an application move from **JDK 24** to **JDK 25/26/27** using the same binaries/sources/flags, or must APIs/VM options be revisited?
- Which **specific workload** does the feature help, and which performance, security, portability, deployment, provider, or framework/agent compatibility risks must be measured?
- When an API is not yet final or depends on HotSpot/vendor specifics, is there a **stable fallback and rollback plan**?

**Knowledge cutoff: 29/11/2026.** Java 24 is a **non-LTS** release past its regular update window. Use JDK 24 in the lab to distinguish features as they stood at that milestone; **never default to Java 24 for long-term production**. For new deployments, choose a vendor-supported JDK and re-verify documentation, APIs, and flags for that release.

This exercise weaves together topics across the module: **Stream Gatherers, Class-File API, virtual threads, AOT, ML-KEM/ML-DSA**, alongside structured concurrency, Scoped Values, Vector API, GC, and compiler/toolchain behavior. Removed or legacy concepts are referenced **only to identify risks**, never as choices for building new products.

## 2. Distinguishing Five Labels — Because Java SE Standard Differs from JDK Product

Learners often lump every feature "without a warning" under **standard**. That is inaccurate for **HotSpot VM** or **`jlink`** capabilities outside the Java SE specification. Therefore, this exercise uses **5 labels** to clarify the 4 major requested categories:

| Label | Definition | Examples in JDK 24 | Primary usage |
|---|---|---|---|
| **S — Standard/final (Java SE)** | API/language feature standardized in Java SE, no longer preview/incubator | `Stream.gather`, `java.lang.classfile`, FFM API, `VarHandle` | Compile and run normally when targeting a supporting release |
| **R — Released/product (JDK/HotSpot)** | JDK/JVM product capability, **not automatically a Java SE API** | AOT class loading/linking, virtual-thread pinning fix, generational-only ZGC | Verify vendor/VM/platform/flags and test on the real runtime |
| **P — Preview** | Complete enough to try, **no guarantee of frozen API/semantics** | `StructuredTaskScope`, `ScopedValue`, primitive patterns, `javax.crypto.KDF` preview | `--enable-preview` wherever preview is used, tied to exact feature release |
| **I — Incubator** | API **in an incubator module**, subject to change or removal | `jdk.incubator.vector` (Vector API) | `--add-modules jdk.incubator.vector` at compile/run; keep a fallback |
| **E — Experimental** | Experimental JVM/GC/performance or non-product feature | Compact Object Headers; Generational Shenandoah | Verify experimental unlock and VM flags per JDK/vendor; benchmark and plan rollback |

**When a question asks for only four groups:** both `S` and `R` are **not preview/incubator/experimental**, yet **explicitly distinguish** `S` (Java SE) from `R` (JDK/HotSpot product). Never assume all `R` capabilities are provided identically across every VM vendor.

### 2.1. Command-Line Flags Are Not Interchangeable

| Category | Compile | Runtime | Limitation |
|---|---|---|---|
| **S** | `javac --release 24 ...` when targeting Java 24 | `java ...` | Fails on older runtimes lacking the API or class-file version |
| **R** | Usually no special compile flag | May need specific product/VM options depending on feature | Availability depends on vendor/build, config, runtime image, and OS |
| **P** | `javac --enable-preview --release 24 ...` | `java --enable-preview ...` | Must use **JDK 24** for Java 24 preview; API may change later |
| **I** | `javac --add-modules jdk.incubator.vector ...` | `java --add-modules jdk.incubator.vector ...` | Module must exist in the runtime; not part of standard Java SE |
| **E** | Usually no special Java compile flag | Example JDK 24: `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` | Flags may become product, change, or be removed across JDKs |

**Note:** `--enable-preview` and `--add-modules` can be combined in one app, yet **neither flag enables the other category**. `--enable-native-access` governs native/restricted methods, **not preview features**. `--add-opens` opens JPMS deep reflection, **not unsupported APIs**.

### 2.2. Preview Class Files Bind to an Exact JDK

Java 24 uses **major class-file version 68**. When a class depends on a preview feature, the compiler emits `68.65535` (minor 65535). Newer JVMs such as Java 25/27 **must not** load a Java 24 preview class file, even with the newer release's `--enable-preview` enabled.

```text
68.0       -> regular Java 24 class file
68.65535   -> Java 24 preview: strictly Java 24 + --enable-preview
69.0       -> regular Java 25 class file
71.0       -> regular Java 27 class file
```

Compiling with `--enable-preview` does not necessarily mark every class as a preview class: **inspect the actual artifact's class-file header** rather than guessing bytecode versions from a build flag.

## 3. Feature Identification Table: Java 24 vs. Current Status

The **JDK 24** column is the classification target for the quiz. The **2026 / JDK 25–27** column keeps you from carrying outdated preview/experimental assumptions into current projects.

| Feature | JEP in JDK 24 | Label in JDK 24 | Later status / notes |
|---|---|---|---|
| **Stream Gatherers** (`Stream.gather`, `Gatherers`) | **485** | **S** | Standard in Java 24+, no preview needed |
| **Class-File API** (`java.lang.classfile`) | **484** | **S** | Standard in Java 24+, replaces ASM where suitable without upgrading legacy frameworks automatically |
| **ML-KEM implementation** (SunJCE) | **496** | **R/S** | Algorithm via **standard KEM API** (since Java 21); provider/PKI/TLS are separate layers |
| **ML-DSA implementation** (SUN) | **497** | **R/S** | Signature algorithm via **standard JCA Signature**; not key encapsulation |
| **Synchronize Virtual Threads without Pinning** | **491** | **R** | HotSpot runtime improvement, not a Java 24 preview API; native pinning still requires measurement |
| **AOT Class Loading & Linking** | **483** | **R** | HotSpot product runtime optimization; JDK 25 JEP 514 simplifies CLI; caches bind to build/app |
| **ZGC: remove non-generational mode** | **490** | **R** | Java 24 ZGC is generational-only; legacy flags should not be used |
| **Link runtime images without JMODs** | **493** | **R** | Depends on whether the **JDK build enabled support**; not universal across vendors |
| **FFM API** | **454 (Java 22)** | **S** | Standard since Java 22; do not call FFM "Java 24 preview" |
| **Virtual threads core API** | **444 (Java 21)** | **S** | Virtual threads finalized in Java 21; JEP 491 improves implementation |
| **Scoped Values** | **487 (4th preview)** | **P** | **Standard in Java 25 — JEP 506**; requires porting off 24 preview API |
| **Structured Concurrency** | **499 (4th preview)** | **P** | **Still preview in JDK 27 — JEP 533 (7th preview)**; API evolved across releases |
| **KDF API** (`javax.crypto.KDF`) | **478 (preview)** | **P** | **Standard in Java 25 — JEP 510**; do not treat Java 24's API as final |
| **Primitive types in patterns/`switch`** | **488 (2nd preview)** | **P** | **Still preview in JDK 27 — JEP 532 (5th)** |
| **Flexible Constructor Bodies** | **492 (3rd preview)** | **P** | **Standard in Java 25 — JEP 513** |
| **Module Import Declarations** | **494 (2nd preview)** | **P** | **Standard in Java 25 — JEP 511** |
| **Simple Source Files and Instance Main Methods** | **495 (4th preview)** | **P** | **Standardized in Java 25 as Compact Source Files — JEP 512**; syntax/scope refined |
| **Vector API** | **489 (9th incubator)** | **I** | **Still incubator in JDK 27 — JEP 537 (12th)**, module `jdk.incubator.vector` |
| **Compact Object Headers** | **450** | **E** | **Product in Java 25 — JEP 519; default ON in Java 27 — JEP 534** |
| **Generational Shenandoah** | **404** | **E** | **Product in Java 25 — JEP 521**, opt-in and VM/vendor-dependent |
| **Permanently Disable Security Manager** | **486** | **R** | **Change removing Security Manager capability**, not a new sandbox API to adopt |
| **Warning on `sun.misc.Unsafe` memory access** | **498** | **R** | Migration warning away from legacy API, **not** an experimental feature |
| **Hybrid ML-KEM + ECDHE TLS 1.3** | **Not in JDK 24** | **N/A** | **JDK 27 — JEP 527**, depends on JSSE/provider and both peers |
| **Standard Key Derivation API** | **Not final in JDK 24** | **P in 24** | **JDK 25 JEP 510**; use standard API on a supporting runtime |

**Support caveat:** a JEP being marked "delivered" **does not mean every JDK distribution enables every VM option or cryptographic provider**, nor does it prove gains on your workload. In particular, test GC/compact headers/AOT on the **exact VM being deployed**.

**Never project today's status backward into the past:** to classify **JDK 24**, answer according to **JDK 24**, and then separately note the migration path to current JDKs.

## 4. Decision Framework for Real Projects

When evaluating a JEP/feature, walk through 7 questions:

1. **What problem does it solve?** E.g., `Gatherers` for stream windowing, `Class-File API` for class-file analysis, Structured Concurrency for task lifecycles, Vector API for SIMD acceleration.
2. **What is the exact target runtime?** Saying "Java 24" is not enough: know the full vendor/build, OS/arch, HotSpot/Zero, dependencies, runtime image, and CI JDK.
3. **What is its status in that release?** Check the JEP + Oracle docs rather than guessing from class names or old blog posts. Record S/R/P/I/E.
4. **What flags/conditions apply?** Preview binds to one release; incubator requires a module; experimental needs flags and build/provider support; product may still be optional.
5. **What is the standard Java alternative?** E.g., `map`/`flatMap`/collectors before Gatherers, `ExecutorService` when preview `StructuredTaskScope` is unacceptable, scalar loops when avoiding incubator Vector API.
6. **What must be measured?** Functional tests, compatibility, p95/p99/throughput, memory/GC, security/providers, interoperability, failure/retry behavior, and canary metrics.
7. **How does it evolve in the next release?** If prototyping on Java 24 preview, plan API migration for Java 25–27 and keep a rollback path.

Even an **S** feature can be wrong if your target runtime is older or the workload sees no benefit. An **R** feature still needs verification when HotSpot-specific. **E/I/P** features are great for **exploration**, yet carry different churn and operational costs than standard APIs.

### Risk Acceptance Matrix

| Criterion | S — standard | R — JDK/VM product | P — preview | I — incubator | E — experimental |
|---|---|---|---|---|---|
| Java SE API commitment | Yes, per release | Not necessarily | Not final | Outside standard | Usually none |
| Activation flags | No preview flag | Possible product flag/config | `--enable-preview` | `--add-modules` | Release-specific experimental VM flags |
| Porting source to later releases | Follows compatibility policy | Check vendor/VM | **API may change** | **Module/API may change** | **Flags/behavior may change** |
| Production usage | Per support matrix | After testing on real runtime | Avoid by default; explicit acceptance needed | Needs fallback and JEP tracking | Sandbox/canary/rollback; no guarantees |
| Minimum evidence | Compile/run/integration | Env + config + measurements | Compiler/runtime flags + migration plan | Module availability + fallback | Flag availability + baseline benchmark |

## 5. How to Take This Assessment (100-Point Scale)

The self-assessment has **5 parts**. **Complete them yourself before reading the answers** in Sections 11–14.

| Part | Requirement | Points |
|---|---|---:|
| **A — Classification** | 20 items, 1 point each, assign exact S/R/P/I/E status in **JDK 24** | **20** |
| **B — Multiple choice** | 10 questions, 2 points each | **20** |
| **C — Decision scenarios** | 6 scenarios, 5 points each | **30** |
| **D — Hands-on labs** | 2 labs, 10 points each, with compile/run evidence | **20** |
| **E — Tech proposal** | One 10-point architecture decision record | **10** |
| **Total** | | **100** |

Learners without JDK 24 installed can complete A/B/C/E via JEP analysis and mark **D not executed**; never mark an unrun lab as PASS. When a security-supported JDK 24 is unavailable, run exercises in an **isolated training environment** with no secrets or production traffic, then use a supported modern JDK to verify the upgrade path.

**Strict self-grading rule:** award no credit for merely naming a JEP. You must accurately state **JDK 24 stability**, **required flags**, **status transitions on newer JDKs**, and **verifiable tests**.

## 6. Part A — Classify 20 Cases (20 Points)

**Task:** for each item, fill in one label **S/R/P/I/E** **as of JDK 24**, not Java 25/27. **S** is Java SE final; **R** is released JDK/HotSpot product or runtime change; **P** is preview; **I** is incubator; **E** is experimental.

When a technology spans both a standard API and a provider implementation, read **exactly what is being asked**. Two entries involving the same area may **not share the same stability tier**.

| ID | Specific feature in JDK 24 | Your label |
|---|---|---|
| A01 | `Stream.gather(...)` and `Gatherers.windowFixed(...)`, JEP 485 | ___ |
| A02 | `StructuredTaskScope`, JEP 499 (Fourth Preview) | ___ |
| A03 | `jdk.incubator.vector`, JEP 489 | ___ |
| A04 | HotSpot AOT class loading/linking cache, JEP 483 | ___ |
| A05 | HotSpot Compact Object Headers, JEP 450 | ___ |
| A06 | `java.lang.classfile.ClassFile`, JEP 484 | ___ |
| A07 | `ScopedValue`, JEP 487 | ___ |
| A08 | Generational Shenandoah, JEP 404 | ___ |
| A09 | `java.lang.foreign.MemorySegment`, FFM final since JDK 22 | ___ |
| A10 | ZGC removal of non-generational mode, JEP 490 | ___ |
| A11 | `jlink` linking runtime images from runtime modules without JMODs if supported by the JDK build, JEP 493 | ___ |
| A12 | `javax.crypto.KDF` API in JDK 24, JEP 478 | ___ |
| A13 | Primitive types in patterns / `instanceof` / `switch`, JEP 488 | ___ |
| A14 | `import module java.base;`, JEP 494 | ___ |
| A15 | Simple Source Files and Instance Main Methods, JEP 495 | ___ |
| A16 | Flexible Constructor Bodies, JEP 492 | ___ |
| A17 | `Thread.ofVirtual()` / virtual-thread API final since JDK 21 | ___ |
| A18 | JDK 24 permanently disables the Security Manager, JEP 486 (runtime change) | ___ |
| A19 | **ML-KEM implementation in SunJCE** added by JEP 496 (not asking about the Java 21 KEM API itself) | ___ |
| A20 | **ML-DSA implementation in SUN provider** added by JEP 497 (not asking about the pre-existing Signature API) | ___ |

**Scoring:** 1 point per correct label. For A19/A20, if you noted "the algorithm runs through a standard API, yet this item asks about a provider implementation rather than a Java SE syntax/language feature," you spotted the exact nuance.

## 7. Part B — Choose the Best Option (20 Points)

Each question has **one best answer**. Record B01–B10 with A/B/C/D.

**B01.** A JDK 24 application needs `Stream.gather(Gatherers.windowFixed(...))`. Which command setup is most appropriate?

- **A.** `--enable-preview` is required at both compile and runtime.
- **B.** `--add-modules jdk.incubator.vector` is required.
- **C.** Use an appropriate JDK 24+ compiler/runtime; **neither flag above is needed** for Gatherers.
- **D.** `-XX:+UnlockExperimentalVMOptions` is required.

**B02.** A `.class` file has major=68, minor=65535 compiled with Java 24 preview. Which statement is true?

- **A.** Runs directly on Java 27 because 27 is newer than 24.
- **B.** Can run on Java 27 if Java 27's `--enable-preview` is passed.
- **C.** Can run only on **Java 24 with preview enabled**; must be ported and recompiled when changing releases.
- **D.** Upgrading ASM alone makes the file run.

**B03.** To try the **Vector API on JDK 24**, which choice is correct?

- **A.** Only `--enable-preview` is needed.
- **B.** Compile/run with `--add-modules jdk.incubator.vector`, confirming the module exists in the JDK.
- **C.** Compact Object Headers flags are required.
- **D.** Vector API became Java SE final in Java 24.

**B04.** Which group does JEP 491 "Synchronize Virtual Threads without Pinning" belong to?

- **A.** A preview API requiring `--enable-preview`.
- **B.** A separate incubator module.
- **C.** A **product runtime change** in JDK 24, distinct from the virtual-thread API already standardized in 21.
- **D.** An experimental GC.

**B05.** A lab project wants to enable **Compact Object Headers on HotSpot JDK 24**. Which command is most appropriate?

- **A.** `java --enable-preview -version`
- **B.** `java --add-modules jdk.incubator.vector -version`
- **C.** `java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version`
- **D.** `java -XX:+UseCompactObjectHeaders -version` is guaranteed across every JDK/VM.

**B06.** Java 24 can call `KEM.getInstance("ML-KEM")`. Which conclusion **must not** be drawn from that alone?

- **A.** SunJCE in a compliant JDK build provides an ML-KEM implementation.
- **B.** You can encapsulate/decapsulate to establish a shared secret.
- **C.** Every TLS 1.3 connection on Java 24 will automatically negotiate hybrid `X25519MLKEM768`.
- **D.** You still need to authenticate the recipient's public key and use a proper protocol.

**B07.** A JDK 24 build has no JMOD files yet includes `jlink`. What does JEP 493 imply?

- **A.** Every JDK 24 build offers identical link-from-runtime behavior regardless of vendor/build.
- **B.** The capability **depends on whether the JDK build enabled support**; inspect `jlink`'s actual capabilities rather than assuming.
- **C.** `jlink` completely replaces class loaders and Java modules.
- **D.** `--enable-preview` is required when linking.

**B08.** A Java 24 application wants a **finalized KDF API** instead of JEP 478 preview. Which path is right?

- **A.** KDF is final in Java 24 if you add the incubator module.
- **B.** Target an appropriate JDK 25+ release and use the standardized API under **JEP 510**, testing compatibility.
- **C.** Pass `--add-opens java.base/javax.crypto`.
- **D.** Use `Signature("ML-DSA")` instead of KDF.

**B09.** Java 24 classes run on JDK 24, yet an older Java agent throws `Unsupported class file major version 68`. What should you do first?

- **A.** Add `--enable-preview`.
- **B.** Disable all unit tests and ship.
- **C.** Pass `-XX:+UnlockExperimentalVMOptions`.
- **D.** Identify the **agent/bytecode parser/ASM/Byte Buddy version in use**, upgrade to a compatible version, and test real bytecode transformations.

**B10.** When selecting APIs for a long-lived production service, which decision balances risk best?

- **A.** Adopt every preview/incubator feature as soon as it appears in a JDK.
- **B.** Prefer final APIs or supported product features; adopt P/I/E only with strong justification, acceptance tests, fallbacks, scoped rollouts, and upgrade plans.
- **C.** Once the application compiles, all runtime risks are solved.
- **D.** Features with smaller JEP numbers are always more stable.

**Scoring:** 2 points per correct answer.

## 8. Part C — Six Decision Scenarios (30 Points)

**How to answer each scenario:** at most 8–12 sentences covering **5 elements**: (1) label and JDK version; (2) flags/preconditions if any; (3) stable alternative or fallback; (4) verification tests/metrics; (5) upgrade/rollback path. **1 point** per well-reasoned element, up to **5 points per scenario**.

### C01. Stream Data While Production Remains on Java 21

A log-processing service needs to batch every 100 records before classifying them. A developer learning Java 24 proposes **Stream Gatherers** because `windowFixed(100)` is concise. However, the current deployment target is Java 21, with no plan yet to upgrade all production JVMs.

**Self-assess:** What status do Gatherers have on JDK 24? Can you compile Gatherers code and drop the JAR onto Java 21? Choose an immediate implementation and a long-term path, along with boundary/throughput tests.

### C02. SIMD for a Multi-Architecture Pricing Pipeline

A pricing service runs on Linux x86-64 and ARM64. The team tests the **Vector API** on JDK 24 and sees a speedup on one CPU but a regression on the other. The late-2026 target runtime is expected to be JDK 27.

**Self-assess:** What status does Vector have on both releases? Which flags/modules are needed? How should `VectorSpecies`/lanes, scalar fallbacks, JIT warmup/correctness/CPU benchmarks be handled? What must not be promised in production?

### C03. Request Fan-Out and Virtual Threads

A REST endpoint calls three upstream APIs in parallel and aggregates the results. The team moved to `Thread.ofVirtual()` and wants to add `StructuredTaskScope` and `ScopedValue` for request context. Evaluation is on JDK 24, while target production is JDK 25+.

**Self-assess:** Do the virtual threads API, JEP 491, Structured Concurrency, and Scoped Values share **the same status**? Which parts need preview on JDK 24? Moving to 25/27, which API finalizes, which stays preview, and which cancellation/timeout/error/observability tests must run?

### C04. Shrinking Heap Without Breaking Latency Budgets

A batch service holds millions of small objects, has high peak RSS, and currently meets p99 latency. The team wants to enable **Compact Object Headers**, test **Generational Shenandoah**, or stay on **G1/ZGC**. Dev VMs run HotSpot JDK 24, targeting JDK 25/27 for deployment.

**Self-assess:** How are those two newer features classified on JDK 24? What are their statuses on JDK 25/27? Why can't you pick a GC/header setting from "heap dropped 10%" on a single run? What baseline and rollback plan are needed?

### C05. Post-Quantum APIs and TLS 1.3

A project requires quantum-resistant protection for TLS connections. Developers see JDK 24 includes **ML-KEM** and **ML-DSA**, and want to derive traffic keys via `javax.crypto.KDF`. The team wants to mark the security requirement complete simply because all three engines instantiate cleanly.

**Self-assess:** Distinguish KEM, signatures, and KDF; which engines/implementations are standard vs. preview in Java 24? Can you claim Java 24 TLS automatically negotiates hybrids? When moving to JDK 27, which interoperability and authentication tests are mandatory?

### C06. Startup, `jlink`, and Application Compatibility

A Java 24 microservice aims to cut startup using **AOT class loading/linking**, package a custom runtime with `jlink`, and relies on a codegen/agent library bundling an older ASM. One environment has JMODs, while another does not.

**Self-assess:** Are JEP 483/493 preview or incubator? What toolchain/vendor conditions apply? Why doesn't a clean build prove major-68 bytecode works with every bytecode transformer? Which startup, correctness, security-update, and rollback checks are needed?

## 9. Part D — Hands-On Labs (20 Points)

The commands below target **JDK 24**. Run them in a personal practice directory, **never** inside the project's knowledge folder. Start each lab by recording:

```bash
java --version
javac --version
```

Confirm **both `java` and `javac` point to JDK 24**. If using JDK 25/27, adapt APIs/flags to that release rather than copying JDK 24 commands verbatim.

### D1 — Comparing Standard vs. Preview (10 Points)

**Step A — Standard API: Stream Gatherers.** Create **`Gather24.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class Gather24 {
    public static void main(String[] args) {
        var result = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();
        System.out.println(result);
    }
}
```

Run:

```bash
javac --release 24 Gather24.java
java Gather24
```

**Expected output:**

```text
[[1, 2], [3, 4], [5]]
```

**No `--enable-preview` needed.** This API is finalized in JDK 24. Compiling with `--release 21` **must fail on the Gatherers API**, because it does not exist in Java 21.

**Step B — Preview: Module Import Declarations.** Create **`ModulePreview24.java`**:

```java
import module java.base;

public class ModulePreview24 {
    public static void main(String[] args) {
        System.out.println(List.of("a", "b").size());
    }
}
```

Start **without preview enabled** and record the **compile error**:

```bash
javac --release 24 ModulePreview24.java
```

Then run:

```bash
javac --enable-preview --release 24 ModulePreview24.java
java --enable-preview ModulePreview24
javap -verbose ModulePreview24
```

Output must print **`2`**. At the top of `javap -verbose`, look for major **68** and **minor `65535`** when the class uses preview module imports. **Do not** expect this Java 24 preview class to run on Java 25 merely by enabling Java 25's preview flag. On **Java 25**, module imports are **final (JEP 511)**—**recompile from source for the target release without preview flags**.

**D1 Grading:**

- 2 points: recorded JDK 24 properly and ran Gatherers without preview.
- 2 points: valid Gatherers output, explained why `--release 21` fails.
- 3 points: captured module-import compile error without preview, then compiled/ran cleanly with `--enable-preview`.
- 3 points: inspected major/minor versions, explained **recompilation requirement** across releases and JEP 511 finalization.

### D2 — Comparing Incubator vs. Experimental (10 Points)

**Step A — Incubator: Vector API.** Create **`Vector24.java`**:

```java
import java.util.Arrays;
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

public class Vector24 {
    public static void main(String[] args) {
        VectorSpecies<Integer> species =
                IntVector.SPECIES_PREFERRED;
        int[] input = new int[species.length()];
        int[] output = new int[species.length()];
        Arrays.fill(input, 3);

        IntVector v = IntVector.fromArray(
                species, input, 0);
        IntVector plusTwo = IntVector.broadcast(species, 2);
        v.add(plusTwo).intoArray(output, 0);

        if (!Arrays.stream(output).allMatch(n -> n == 5)) {
            throw new AssertionError("Vector result mismatch");
        }
        System.out.println("lanes = " + species.length());
        System.out.println("all values equal 5");
    }
}
```

Try compiling **without adding the module**, and observe the error:

```bash
javac Vector24.java
```

Then compile/run with the module:

```bash
javac --add-modules jdk.incubator.vector Vector24.java
java --add-modules jdk.incubator.vector Vector24
```

Some JDKs emit an **incubating module warning**, which is expected. `species.length()` varies by CPU/JDK—**never hard-code 4/8/16 lanes**. **No `--enable-preview`** is required for the Vector API. If a custom runtime lacks the module, update the JDK/module graph or fall back to scalar code.

**Step B — Experimental VM Option on HotSpot JDK 24.**

On a supporting **64-bit HotSpot JDK 24**, verify the flag:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -version
```

On Windows PowerShell, place it on one line instead of using `\`:

```powershell
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version
```

If a JDK/vendor/VM omits the option, **record the limitation rather than substituting unrelated flags**. This flag is unnecessary for Vector API and never replaces `--add-modules`.

Comparison note: on **JDK 25**, Compact Object Headers became a **product option** needing no experimental unlock (JEP 519), **still off by default**. On **JDK 27**, Compact Object Headers are **enabled by default** via JEP 534, while optionally disableable via product flag where supported. **Never treat a single `java -version` run as a heap benchmark.**

**D2 Grading:**

- 3 points: compiled/ran Vector properly with `--add-modules`, recorded warnings/output.
- 2 points: CPU-adaptive species choice and understanding **correctness + scalar fallback**.
- 2 points: clearly distinguished incubator module flags from experimental unlock/VM options.
- 3 points: contrasted COH across JDK 24/25/27, outlined heap/RSS/p95/p99 measurements and rollback.

## 10. Part E — Writing a Brief Architecture Decision (10 Points)

**Prompt:** a new team can choose **a regularly patched Java 25 LTS or a newer supported JDK**, needs lower startup and memory, higher data-pipeline throughput, and high connection concurrency. The team may study Java 24, yet **wants to avoid unnecessary preview/experimental APIs in core production code**.

Write **one ADR (Architecture Decision Record) of 250–350 words** following this template:

```text
ADR: Java Feature Selection for Service X
Target runtime / vendor / patch:
Requirements and SLOs:
Selected features (with target-release status):
Deferred or prototype-only features (rationale):
Required flags/configs, if any:
Tests / benchmarks / security & compatibility checks:
Fallback plan and JEP review trigger:
Rollout and rollback plan:
```

**Scoring E (10 points):** 2 pts runtime & SLOs; 2 pts accurate status **per target release** (not copied from JDK 24); 2 pts well-matched features + fallbacks; 2 pts measurable tests/benchmarks/security/interop; 2 pts rollout/rollback/ownership. Multiple valid designs qualify if trade-offs are well reasoned.

## 11. Part A Answer Key — Classification with Explanations

**Check only after completing the exercise.** Answers always reflect **JDK 24 status**; notes highlight migration steps when upgrading JDKs.

| ID | Answer | Short explanation |
|---|---|---|
| **A01** | **S** | JEP 485 finalizes Stream Gatherers in JDK 24. |
| **A02** | **P** | Structured Concurrency is Fourth Preview (JEP 499), remaining Seventh Preview in JDK 27 (JEP 533). |
| **A03** | **I** | Vector API Ninth Incubator (JEP 489), `jdk.incubator.vector`; still incubating in JDK 27 (JEP 537). |
| **A04** | **R** | JEP 483 is a HotSpot AOT runtime optimization, neither a preview Java SE API nor Vector incubator. |
| **A05** | **E** | Compact Object Headers are experimental in JDK 24 (JEP 450), product in JDK 25, default ON in JDK 27. |
| **A06** | **S** | Class-File API became Java SE standard in JDK 24 (JEP 484). |
| **A07** | **P** | Scoped Values Fourth Preview (JEP 487) in 24; standardized in JDK 25 (JEP 506). |
| **A08** | **E** | Generational Shenandoah is experimental in JDK 24 (JEP 404); product in JDK 25 (JEP 521). |
| **A09** | **S** | FFM API has been standard since JDK 22 (JEP 454), so not preview in JDK 24. |
| **A10** | **R** | JEP 490 is a product GC change: Java 24 ZGC is generational-only. |
| **A11** | **R** | JEP 493 is a released `jlink` feature conditioned on **JDK build/vendor**, not a Java SE language standard. |
| **A12** | **P** | KDF API in JDK 24 is preview (JEP 478), final in JDK 25 (JEP 510). |
| **A13** | **P** | Primitive types in patterns is Second Preview (JEP 488), still preview in JDK 27 (JEP 532). |
| **A14** | **P** | Module Import Declarations JDK 24 Second Preview (JEP 494); final in JDK 25 (JEP 511). |
| **A15** | **P** | Simple Source Files and Instance Main Methods Fourth Preview (JEP 495); final under a new name in JDK 25 (JEP 512). |
| **A16** | **P** | Flexible Constructor Bodies Third Preview (JEP 492); final in JDK 25 (JEP 513). |
| **A17** | **S** | Virtual-thread API has been standard since Java 21 (JEP 444), not "turned into preview" by JEP 491. |
| **A18** | **R** | JEP 486 permanently disables Security Manager; this is a product runtime change, **not** an experimental sandbox API. |
| **A19** | **R** | JEP 496 adds the ML-KEM **implementation** to JDK 24; the KEM engine API has been standard since JDK 21. |
| **A20** | **R** | JEP 497 adds the ML-DSA **implementation** via standard JCA Signature; requires provider/interop awareness, not preview APIs. |

**Grading:** 1 point per exact match, max 20. If you labeled A19/A20 **S** because their engine APIs are standard, adjust per the prompt's focus on **implementation**. What matters is not pedantry, but **distinguishing API tier from implementation**—state both explicitly in formal reviews.

**Diagnostic patterns:** missing several of A02/A07/A12/A13–A16 indicates confusion over **release-bound previews**; missing A03/A05/A08 indicates mixing **incubator modules** with **experimental VM features**; missing A04/A10/A11/A18–A20 indicates confusing **JDK product changes** with Java SE specs.

## 12. Part B Answer Key — Choices and Rationales

| ID | Answer | Why? |
|---|---|---|
| **B01** | **C** | Gatherers are final in JDK 24, needing no preview/incubator/experimental flags. |
| **B02** | **C** | Class file `68.65535` binds to Java 24 preview; JDK 27 rejects it even with 27 preview enabled. |
| **B03** | **B** | `jdk.incubator.vector` is an incubating module requiring `--add-modules`. |
| **B04** | **C** | JEP 491 improves HotSpot's `synchronized` virtual-thread implementation without changing virtual-thread API status. |
| **B05** | **C** | Compact Object Headers on JDK 24 are experimental, needing unlock + flag on a supporting VM. |
| **B06** | **C** | JDK 24's ML-KEM primitive **does not make TLS 1.3 automatically use hybrid**; JEP 527 is JDK 27 and requires peer support. |
| **B07** | **B** | JEP 493 works only when the **JDK build enables support**; check vendor details. |
| **B08** | **B** | KDF API finalized in Java 25 (JEP 510); JDK 24 is still preview (JEP 478). |
| **B09** | **D** | Class-file 68 parser errors must be fixed in the actual bytecode-reading agent/library, not with random JVM flags. |
| **B10** | **B** | Combines current stability status, operational constraints, measurements, and fallbacks/rollbacks. |

Part B score = correct count × 2. Missing both B05 and B03 means reviewing the flag table in Section 2.1; missing B06/B07/B09 signals a tendency to **equate API/tool presence with deployment-environment readiness**.

## 13. Suggested Part C Answers — Conditional Reasoning

The guides below illustrate **one answer covering all 5 elements**. Alternative approaches earn full credit when well scoped and backed by equivalent tests and rollback plans.

### C01 — Stream Gatherers and Java 21 Target

- **Status:** `Gatherers`/`Stream.gather` are **S** in JDK 24 (JEP 485), yet **absent in Java 21**. A `--release 24` major-68 class file will not run on JVM 21 either.
- **Flags:** no preview needed on Java 24; targeting Java 21 means **do not use Java 24 APIs**. Build with `javac --release 21` or an aligned toolchain.
- **Fallback:** write stateful batching loops, custom collectors, or Java 21-compatible libraries; unit-test empty streams, undersized tail batches, exact boundaries, and safe sequential/parallel behavior.
- **Measure:** verify output correctness, throughput, allocation rates, backpressure, and peak load vs. a Gatherers prototype on JDK 24/25.
- **Upgrade:** adopt Gatherers only once all runtimes, agents, and dependencies move to a patched JDK supporting Java 24 APIs, using canary and rollback.

### C02 — Vector API Across x86-64 and ARM64

- **Status:** Vector API is **I in JDK 24 (JEP 489)** and remains **I in JDK 27 (JEP 537)**; not Java SE final despite multiple incubator rounds.
- **Flags:** on each supporting JDK, compile/run with `--add-modules jdk.incubator.vector`, ensuring custom runtime images include the module.
- **Fallback:** maintain an equivalent scalar algorithm. Use `VectorSpecies`/`length()`/`loopBound()` and masks for non-multiple tails; never hard-code vector widths or instruction sets.
- **Measure:** correctness on empty/odd-length/overflow inputs matching scalar output; JMH or load-matched benchmarks tracking warmup, CPU flags, x86-64/ARM64 differences, p99/throughput, and GC allocations.
- **Upgrade:** pin JDK versions, monitor incubator API changes across releases, isolate vector code behind an interface, and keep rollback to scalar ready.

### C03 — Virtual Threads + Structured Concurrency + Scoped Values

- **Status:** virtual threads API **S since JDK 21**; JEP 491 is **R/JDK 24 runtime improvement**. `StructuredTaskScope` is **P** in JDK 24 and **still P in JDK 27**. `ScopedValue` is **P** in JDK 24 and **S in JDK 25**.
- **Flags:** basic virtual threads need no preview; JDK 24 preview APIs require matching preview flags at compile and runtime. On JDK 25, `ScopedValue` is standard while Structured Concurrency stays preview; **never copy JDK 24 preview scope code verbatim** where APIs changed.
- **Fallback:** explicit `ExecutorService`/`CompletableFuture` with explicit cancellation/timeouts if preview is disallowed; pass context explicitly via immutable records instead of preview `ScopedValue`.
- **Tests:** timeouts, upstream failures, cancellation and interruption, shutdown, request context isolation, leaks, thread counts, p95/p99, and JFR/observability.
- **Upgrade:** encapsulate Structured Concurrency in an isolated module, review target JDK JEPs/APIs, and maintain a stable fallback implementation for rollback.

### C04 — Compact Object Headers and Generational Shenandoah

- **Status:** on **HotSpot JDK 24**, both **Compact Object Headers (JEP 450)** and **Generational Shenandoah (JEP 404)** are **E**. Java 25: COH **product JEP 519, default off**; Generational Shenandoah **product JEP 521, opt-in**. Java 27: COH **default ON JEP 534**, GC choice remains vendor/option-dependent.
- **Flags:** on JDK 24, COH needs `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`; verify GC modes/options with `java -XX:+PrintFlagsFinal` and vendor docs rather than guessing across versions.
- **Fallback:** keep working **G1** as baseline; evaluate generational ZGC or Shenandoah if latency/throughput/heap demands it. **Non-generational ZGC was removed** in JDK 24 (JEP 490).
- **Measure:** warmed-up baselines; peak RSS, Java heap, allocation rates, GC pause distributions, p95/p99, CPU, throughput, tail latencies, OS/container limits, and realistic traffic.
- **Upgrade:** test one variable at a time (GC or COH), canary, watch for regressions, and roll back tested VM configs/runtime bundles—never equate header-byte math with guaranteed process-wide RSS drops.

### C05 — ML-KEM, ML-DSA, KDF, and TLS

- **Status:** Java 24 provides **ML-KEM (JEP 496, SunJCE)** and **ML-DSA (JEP 497, SUN)** under standard JCA/JCE engines, **not preview**. KEM handles key encapsulation, ML-DSA handles digital signatures. **`javax.crypto.KDF` is preview in JDK 24** and **final in JDK 25 (JEP 510)**.
- **Flags:** ML-KEM/ML-DSA engines need no preview; Java 24 KDF requires preview flags unless using stable key-derivation code or deploying on JDK 25+ with final KDF.
- **Fallback:** rely on a **vetted/supported TLS stack** rather than hand-rolling a protocol around KEM primitives. Authenticate public keys/certificates; use KDF/HKDF and AEAD per protocol specs.
- **Tests:** two-peer interop, TLS 1.3 negotiated named groups, certificate paths, downgrade/error handling, nonce uniqueness, key rotation, and FIPS/provider/HSM compatibility.
- **Upgrade:** **JDK 27 JEP 527** adds hybrid ECDHE+ML-KEM TLS 1.3, requiring both peers' support. Claim "hybrid active" only after observing the negotiated group (e.g., `X25519MLKEM768`) and security policy compliance in real handshakes.

### C06 — AOT, `jlink`, ASM, and Deployment

- **Status:** **JEP 483 AOT class loading/linking** is **R/HotSpot product**; **JEP 493 JMOD-less `jlink`** is **R**, **dependent on JDK build vendor**. Neither uses `--enable-preview` or Vector incubator flags.
- **Preconditions:** AOT caches require matching JDK 24 training/creation/production steps; JDK 25 JEP 514 simplifies the CLI. `jlink` must genuinely support link-from-runtime with all required modules and providers; never infer JEP 493 support across every JDK 24 distribution.
- **Fallback:** standard JVM/JAR startup without AOT cache, and full JDK or JMOD-backed custom runtimes; upgrade ASM/Byte Buddy/agents to versions supporting major 68.
- **Measure:** startup p50/p95, warmup, heap/RSS/OCI image size, correctness/reflective loading, JCA/TLS providers, javaagents, and lazy paths on the final packaged artifact—not just `javac`.
- **Upgrade:** AOT caches/custom runtimes bind to **JDK/vendor/build, OS/arch, and classpath/module graph** and must be rebuilt on security patches or code updates; canary and roll back tested image/cache/agent bundles together.

**Grading note:** up to 5 points per scenario across the 5 elements. Do not penalize alternative choices when constraints, tests, and rollbacks are clearly justified.

## 14. Parts D and E — Verification and Sample Solutions

### 14.1. D1: What Proves Standard Differs from Preview?

**Expected output** of the standard program:

```text
[[1, 2], [3, 4], [5]]
```

`Gatherers.windowFixed(2)` batches two elements per window, and the final window can contain **fewer than 2 elements**. Under `--release 21`, compilation fails because Java 21 lacks `Gatherers`, **not** because Gatherers are "incubating" or "missing preview."

For `ModulePreview24.java`, compiling **without** `--enable-preview` on JDK 24 must fail because `import module` is preview syntax. With preview enabled at compile and runtime on JDK 24, the program prints:

```text
2
```

If `javap -verbose` reports `major version: 68` and `minor version: 65535`, the class depends on Java 24 preview. That is stronger evidence than verbal claims. **Never run** a 24 preview class on JDK 25 via 25's preview flag; recompile targeting Java 25 where module imports are **standard**.

**Example full self-explanation:** "I chose Gatherers because it is standardized in Java 24 with no preview needed. Module imports on the same JDK are still preview, requiring `--enable-preview` at compile/run and preview class-file tracking. When upgrading to Java 25, we must recompile rather than carrying preview binaries across JVMs."

### 14.2. D2: What Proves Incubator Differs from Experimental?

With `Vector24`, a JDK 24 supporting `jdk.incubator.vector` and the right flags prints something like:

```text
WARNING: Using incubator modules: jdk.incubator.vector
lanes = <platform-dependent count>
all values equal 5
```

Warning wording and ordering vary by JVM. **Never hard-code lane count**: `IntVector.SPECIES_PREFERRED` varies by hardware and JIT. The value **5** comes from 3 + 2 and is verified independently of lane count. For real inputs not divisible by vector width, add a tail loop or mask and validate against a scalar reference.

`java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -version` only proves the option can be enabled on **HotSpot JDK 24**; proving value requires workload benchmarks measuring Java heap, RSS/CPU, startup, and latency. On **JDK 25**, the option is product; on **JDK 27**, it defaults ON. **Never blindly carry old experimental flag pairs forward** without consulting the target JDK's documentation.

**If the incubator module or VM option is absent:** record `NOT SUPPORTED BY THIS RUNTIME`, exact vendor/build, and reason. That is a valid verification outcome; **never** swap in an unrelated flag to fake a PASS.

### 14.3. Sample ADR Meeting Part E Requirements

> **ADR — Log Aggregation and High-Concurrency Request Service (Illustrative)**
>
> **Runtime:** deployed on regularly patched JDK 25 LTS with pinned vendor/build and container digest. Targets: p99 increase ≤ 5%, throughput +10% or RSS −10% under matched workload.
>
> **Selected:** `Stream.gather` for clean batching; `Thread.ofVirtual()` for I/O-bound request handling paired with downstream concurrency limits. Evaluate AOT cache for startup while retaining non-AOT JVM mode as fallback. Use standard Class-File API if internal bytecode inspection is needed rather than blindly overriding third-party framework ASM versions.
>
> **Deferred / prototype-only:** Structured Concurrency because it remains preview on JDK 25; Vector API because it stays incubating—explore only in an isolated module with scalar fallback. Compact Object Headers are product in Java 25 yet default off: enable only if heap/RSS, GC pauses, and p99 benchmarks pass; do not copy Java 24 experimental flags.
>
> **Verification:** clean builds, framework/agent compatibility, I/O stress with semaphores/backpressure, GC/JFR profiling, 3 warmup/canary checks measuring startup/throughput/RSS/p99, TLS checks, and AOT cache rebuild validation.
>
> **Rollout:** staged canary 5% → 25% → 100% with atomic rollback of runtime + app + agents + cache owned by the runtime team. Re-evaluate JEPs on future JDK upgrades.

This ADR is **one conditional illustration**, not a prescription to copy these exact numeric SLOs to every system. Every team must define SLOs grounded in its own traffic and budgets.

## 15. Interpreting Your Score and Next Steps

| Total score | Interpretation | Next step |
|---|---|---|
| **90–100** | Strong grasp of API/VM statuses and acceptance design | Review a real migration plan; verify peers, providers, and build artifacts |
| **75–89** | Mostly solid with a few operational gaps | Review misclassified labels/flags; redo Part C and labs lacking evidence |
| **60–74** | Basic concepts understood, weak on version/rollback reasoning | Redo A/B, check JVM targets, compile/run flags, and preview/multi-release rules |
| **Below 60** | Risk of misapplying preview/incubator/experimental features | Re-read Sections 2–4, practice compiling/running, and debug each error |
| **Labs unrun** | Current score is **incomplete** | Do not claim production readiness; run Part D or explicitly document unexecuted items |

### Misconceptions to Fix Before Deploying

| Incorrect statement | Accurate replacement |
|---|---|
| "Every feature in Java 24 is standard." | Classify S/R/P/I/E individually **as of JDK 24**. |
| "If it's not preview, it must be Java SE standard." | AOT, GC, and several tools are **JDK/HotSpot product** features, not Java SE specs. |
| "To use Vector API, just enable preview." | Vector is **incubator**, typically needing `--add-modules jdk.incubator.vector`. |
| "Experimental means passing `--enable-preview`." | Usually a VM option with experimental unlock, distinct from preview language/API features. |
| "If it runs on JDK 24, Java 21 can run the build." | Check `--release`, class-file major/minor, JDK APIs, and third-party dependencies. |
| "Java 24 preview class files run on Java 27 with preview on." | JVMs load preview classes **only from their exact release**. |
| "Scoped Values and Structured Concurrency have the same status on JDK 27." | Scoped Values **finalized in 25**; Structured Concurrency **remains preview in 27**. |
| "Vector incubator must be final after so many years." | **Still incubator in JDK 27**, see JEP 537. |
| "Compact Headers are permanently experimental." | JDK 24 E, JDK 25 product, JDK 27 default ON. |
| "ML-KEM in JDK 24 means TLS 1.3 automatically uses hybrid." | ML-KEM primitives differ from **JDK 27 JEP 527 hybrid TLS**, requiring peer support and real handshakes. |
| "AOT cache is a standalone native Java executable needing no JVM." | JEP 483 is a **HotSpot class-loading/linking cache**, not compiling JARs into native images. |
| "Old ASM versions understand Java 24 bytecode as long as JVM 24 runs." | Bytecode readers/agents have **independent** version compatibility and must be upgraded/tested. |
| "Any `-XX` flag is stable product." | Many flags are experimental/diagnostic or change across JDKs. |
| "Having KEM/Signature providers makes cryptography secure." | Verify key auth, parameter sets, policies, interop, TLS/AEAD/KDF, HSMs, and log hygiene. |
| "Java 24 still runs, so leave production on it indefinitely." | Choose a **maintained JDK** with security patches and retest all features for the target release. |

### End-of-Lesson Readiness Checklist

- [ ] Recorded feature status **in JDK 24** without mixing up Java 25–27 status.
- [ ] Distinguished **Java SE final** from **HotSpot/JDK product**.
- [ ] Know `--enable-preview`, `--add-modules`, `-XX:+UnlockExperimentalVMOptions`, and when no flags are needed.
- [ ] Know minor `65535` marks a **release-bound** preview class and Java 24 major is `68`.
- [ ] Adopt Gatherers/Class-File API where runtime supports them; never call them incubator.
- [ ] Understand virtual threads finalized in JDK 21 and JEP 491 is a JDK 24 runtime improvement.
- [ ] Know Scoped Values/KDF finalized in Java 25 while Structured Concurrency/Vector remain non-final in JDK 27.
- [ ] Know Compact Object Headers and Generational Shenandoah shifted status from 24 to 25, and COH defaults ON in 27.
- [ ] Distinguish ML-KEM/ML-DSA primitives and verify TLS hybrid behavior in actual handshakes.
- [ ] Know AOT/`jlink` depend on runtime builds and require rebuilding/retesting across JDK updates.
- [ ] Have fallbacks, canary plans, metrics, and rollbacks for P/I/E or VM-dependent product features.
- [ ] Never mark a lab PASS without compile/run evidence on the target JDK.
- [ ] Audit third-party dependencies, annotation processors/agents, OS/arch, cryptographic providers, and final artifacts.

## 16. Process for Re-Assessing Future Java Releases

When a new JDK arrives, **never reuse the Section 3 table blindly**. Follow this workflow:

```text
Identify target JDK + vendor + exact build
                  |
                  v
Read JEPs / Release Notes / Java SE API docs for that exact release
                  |
                  v
Label S (final Java SE), R (JDK product), P/I/E, or removed
                  |
                  v
Verify flags, module graph, and class-file major/minor
                  |
                  v
Compile and run real examples / probes
                  |
                  v
Test frameworks / agents / providers / GC / perf / interop
                  |
                  v
Decide adoption or fallback; record ADR + rollback plan
```

**Final check — preview/incubator:** suppose a library advertises "Java 27 compatible" yet uses `StructuredTaskScope` and `jdk.incubator.vector`; can it treat both as **standard Java SE**? **No.** On JDK 27, Structured Concurrency is still preview and Vector is still incubator. The distributor must document required flags, module availability, API changes, fallback options, and tests.

**Final check — standardization:** does a library using `ScopedValue` on Java 27 need `--enable-preview` solely because it was preview in Java 24? **No.** It finalized in Java 25. However, code written against Java 24 preview **may need updates and recompilation**; "finalized" does not make old preview sources or binaries automatically compatible.

**Final check — JVM defaults:** does JEP 534 enabling Compact Object Headers by default on JDK 27 mean Java 24's `-XX:+UnlockExperimentalVMOptions` is the only way to turn it on? **No.** Both status and defaults changed; check the newer runtime's configuration.

## 17. Official and Current Sources

**Versioning mechanisms and usage:**

1. [Oracle — Java 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — complete inventory of final/preview/incubator/experimental features in JDK 24.
2. [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — JEPs promoted to final/product in JDK 25.
3. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — Structured Concurrency preview, Vector incubator, default Compact Headers, and hybrid TLS.
4. [Oracle — Using Preview Features, JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — `--enable-preview` at compile/run.
5. [Oracle — `javac` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `--release`, preview, and module flags.
6. [Oracle — ClassFileVersion, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/ClassFileVersion.html) — major/minor versions and preview `65535`.
7. [OpenJDK — JEP 12: Preview Features](https://openjdk.org/jeps/12) and [JEP 11: Incubator Modules](https://openjdk.org/jeps/11) — lifecycle mechanisms and commitments for both categories.

**Standard/product features in Java 24:**

8. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) and [JEP 484: Class-File API](https://openjdk.org/jeps/484) — Java SE standard.
9. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444) and [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — standard API since 21, HotSpot improvement in 24.
10. [OpenJDK — JEP 483: AOT Class Loading & Linking](https://openjdk.org/jeps/483) and [JEP 514: AOT Command-Line Ergonomics](https://openjdk.org/jeps/514) — 24/25 runtime optimization.
11. [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) and [JEP 490: ZGC Non-Generational Removal](https://openjdk.org/jeps/490) — build-dependent `jlink` and GC change.
12. [OpenJDK — JEP 496: ML-KEM](https://openjdk.org/jeps/496), [JEP 497: ML-DSA](https://openjdk.org/jeps/497), [JEP 527: Hybrid TLS 1.3](https://openjdk.org/jeps/527) — distinguishing provider primitives from TLS protocol support.
13. [OpenJDK — JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API standard since JDK 22.

**Preview, incubator, experimental, and status transitions:**

14. [OpenJDK — JEP 499: Structured Concurrency 4th Preview](https://openjdk.org/jeps/499), [JEP 533: 7th Preview](https://openjdk.org/jeps/533) — still preview in JDK 27.
15. [OpenJDK — JEP 487: Scoped Values 4th Preview](https://openjdk.org/jeps/487), [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — final in JDK 25.
16. [OpenJDK — JEP 478: KDF Preview](https://openjdk.org/jeps/478), [JEP 510: KDF API](https://openjdk.org/jeps/510) — final in JDK 25.
17. [OpenJDK — JEP 489: Vector 9th Incubator](https://openjdk.org/jeps/489), [JEP 537: 12th Incubator](https://openjdk.org/jeps/537) — still incubator in JDK 27.
18. [OpenJDK — JEP 450: Compact Object Headers Experimental](https://openjdk.org/jeps/450), [JEP 519: Product](https://openjdk.org/jeps/519), [JEP 534: Default](https://openjdk.org/jeps/534) — JDK 24→25→27 progression.
19. [OpenJDK — JEP 404: Generational Shenandoah Experimental](https://openjdk.org/jeps/404), [JEP 521: Product](https://openjdk.org/jeps/521) — Java 24→25 status change.
20. [OpenJDK — JEP 488: Primitive Patterns 2nd Preview](https://openjdk.org/jeps/488), [JEP 532: 5th Preview](https://openjdk.org/jeps/532) — still preview in JDK 27.
21. [OpenJDK — JEP 494: Module Import Declarations 2nd Preview](https://openjdk.org/jeps/494), [JEP 511: Standard](https://openjdk.org/jeps/511) — final in JDK 25.
22. [OpenJDK — JEP 495: Simple Source Files 4th Preview](https://openjdk.org/jeps/495), [JEP 512: Compact Source Files](https://openjdk.org/jeps/512) — finalized with updated name/syntax.
23. [OpenJDK — JEP 492: Flexible Constructor Bodies 3rd Preview](https://openjdk.org/jeps/492), [JEP 513: Final](https://openjdk.org/jeps/513) — final in JDK 25.
24. [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — current status of recent features.
