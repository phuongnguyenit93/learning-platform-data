# Impact on Packaging, Deployment, and Build Reproducibility

## 1. Why Does Weaving Timing Affect the Entire Release Process?

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates a cross-cutting concern; a **pointcut** selects interceptable *join points*; **advice** defines behavior running at them. **Weaving** is how aspects are combined with the target program so that advice executes at matching join points.

Weaving timing determines not only "when advice is attached," but also directly impacts:

- **Release artifacts:** are woven classes/JARs shipped, or a raw JAR accompanied by a runtime weaver, agent, or proxies?
- **Dependencies and packaging:** which weaving tool, runtime library, pointcut config, JDK version, and classloader must be present?
- **Verification timing:** are pointcut/bytecode errors caught at build time, class-load time, or when a real call traverses an interceptor?
- **Deployment and rollback:** do you need to rebuild artifacts, change agents/flags, or recreate proxy chains?
- **Reproducibility:** which inputs must be pinned so two builds yield identical bytes and two runtime environments yield equivalent advice behavior?

A key distinction:

> **Reproducible build**: identical controlled inputs produce identical final artifacts according to published criteria. **Reproducible deployment**: identical artifacts with identical environment/interception configuration produce equivalent advice scope and behavior.

The two goals are related, yet **two JARs with the same SHA-256 do not automatically guarantee advice runs identically** when agents, proxy wiring, or runtime configs differ.

This lesson covers **general and advanced AOP/Aspects**, focusing on weaving timings and architectural consequences. All Java examples run standalone on JDK 17+ without requiring a specialized AOP engine.

## 2. Four Models to Distinguish

| Model | When Behavior Is Combined/Intercepted | What Is Deployed |
| --- | --- | --- |
| **Compile-time weaving (CTW)** | During the compilation/build step | Artifacts typically already contain woven code |
| **Post-compile/binary weaving** | After compile, before runtime | Raw artifact and woven artifact are two states to manage |
| **Load-time weaving (LTW)** | When the JVM loads or defines classes | Can be raw bytecode alongside runtime weaver/agent/config |
| **Runtime proxy/interceptor** | When actual calls traverse a wrapper | Target bytecode can remain intact; behavior lives in the proxy chain |

JVM technologies may also provide **retransformation/redefinition** for already-defined classes, depending on agent/JVM capabilities. This is a distinct mechanism from ordinary LTW and from proxies.

Overview diagram:

~~~text
CTW:
source + aspects -> compile/weave -> woven classes -> package -> JVM

Binary:
source -> javac -> raw classes -> weaver -> woven classes -> package -> JVM

LTW:
source -> javac -> raw JAR -----------+
weaver agent + policy ---------------+-> JVM class loading -> transformed class

Runtime proxy:
source -> javac -> app.jar -> create proxy -> intercept -> target
~~~

Two common confusions:

1. **Static weaving does not mean advice runs at build time.** Composition occurs early; advice still runs when join points occur in the executing program.
2. **LTW is not synonymous with proxies.** LTW typically transforms class bytecode during loading, whereas a proxy routes calls through an intermediary object without necessarily modifying target bytecode.

## 3. Compile-Time Weaving: Everything Critical Happens in the Build

With CTW, the compiler/weaver combines business code and aspects and produces classes or artifacts carrying AOP behavior. When released, the build already contains interception logic wherever the tool actually supports and wove it.

~~~text
pinned source + pinned dependencies + aspect definitions
                         |
                compiler/weaver
                         |
                    woven classes
                         |
                  package / test
                         |
                    release.jar
~~~

**Packaging impact:**

- The final artifact is the product of **compiler plus weaver**, not `javac` alone.
- Runtime may still require advice support libraries used by the tool, even after weaving finishes.
- Signing or hashing the JAR must happen **after** all bytecode transformations and final packaging.
- Testing can run directly on the woven classes/JAR, yielding concrete evidence for the release.

**Deployment impact:**

- Modifying aspect or pointcut definitions typically leads to **rebuilding/redeploying** impacted artifacts.
- If a build was woven incorrectly, changing runtime config usually cannot fix the already-combined bytecode unless the technology provides another mechanism.
- Stack traces and debugging may reflect transformed code; proper source mappings and symbols are needed.
- Weaving some join points **does not guarantee** other join point kinds were intercepted.

**Reproducibility impact:**

- Weaver version, transformation order, input classpath, generated metadata, and output packaging are all inputs that must be controlled.
- Identical source with a different weaver or weaving flags can emit different classes.
- A non-deterministic tool can emit different bytecode even when source is unchanged.
- Unit tests running only raw code are insufficient: **integration tests on the final woven artifact** prove advice is triggered.

Do not claim CTW "is always faster" than other models: advice still incurs runtime overhead; JIT, logging, I/O, join point counts, and implementation all affect performance.

## 4. Binary Weaving: Guarding the Raw vs. Woven Boundary

In **post-compile weaving**, compiled classes pass through another transformation step:

~~~text
source -> javac -> build/raw-classes/
                         |
                       weave
                         |
                         v
                 build/woven-classes/
                         |
                       package
                         |
                         v
                    release.jar
~~~

Keeping the two output types separate brings major benefits:

- Knowing precisely the **weaving input** and **weaving output**, aiding bytecode comparison.
- Avoiding accidentally feeding woven classes as raw input into the next build.
- Running tests against both raw and woven classes to isolate instrumentation bugs.
- Tracing easily which classes were woven, by which tool, and which version.
- Reducing the risk of **double weaving** if a packaging pipeline further instruments already-transformed bytecode.

A risky pipeline:

~~~text
compile -> output/
weave output/ -> output/
package output/
next build reuses output/ as raw input -> weaves again
~~~

The second weave pass may be rejected, skipped, or insert duplicates, **depending on the tool**. Do not assume "weaving twice always doubles advice execution" or "weavers are always idempotent."

### Placement of Signing and Shading

If a JAR carries integrity signatures, modifying class entries **after signing** can invalidate the signatures. Complete all weaving, shading, relocation, and archive packaging before signing the final release artifact.

Tools that rename packages/classes or merge libraries into an uber-JAR can alter signatures that pointcuts depend on. Whether to "weave then relocate" or "relocate then weave" must be decided by the pipeline and tested on the actual artifact; there is no single order fitting every tool.

## 5. Load-Time Weaving: Deployment Itself Becomes Part of Weaving

**Load-time weaving (LTW)** typically transforms class bytecode before or while the JVM defines classes. The application may ship original bytecode, yet runtime needs all components in place for weaving to occur.

| Runtime Input | Control Question |
| --- | --- |
| Weaver/agent binary | Is it the exact approved version and checksum? |
| Aspect/pointcut config | Does it have the same policy and class scope? |
| JVM version and options | Does it support the bytecode and required instrumentation capabilities? |
| Classloader | Which loader defines the target class? |
| Load order | Was the transformer registered **before** target classes loaded? |
| Module system | Are there access/transformation restrictions on classes? |
| Other agents | Are there overlapping policies or differing transformer chains? |
| Startup lifecycle | Which classes load early, and which load lazily? |
| Error policy | When weaving fails, does the app fail-open or fail-closed? |

**The same `app.jar` SHA-256 with a different agent version** can produce different behavior. Therefore, deployment manifests should record not only the app artifact hash, but also **weaver/agent/config and relevant JVM flags**.

If an agent is enabled after target classes are already defined, ordinary LTW may miss those classes. Some instrumentation mechanisms support retransformation/redefinition of loaded classes, but carry their own permissions and limits; **do not treat them as automatic LTW**.

Another issue is **classloader identity**. Classes with the same name from two loaders can be two independent runtime classes. If one host loads via loader A and another via loader B, weaving scope and interception checks can differ even with identical artifact contents.

## 6. Runtime Proxy/Interceptor: Advice Can Change Even When the JAR Does Not

A system can create proxies at runtime and route calls through a handler:

~~~text
Caller -> Proxy / Interceptor -> Target method
             |
        match policy?
        before / after / around behavior
~~~

**Prerequisite:** the caller must hold the **proxy reference** at the boundary to be intercepted. Callers invoking the target directly will bypass that proxy; internal calls via `this.otherMethod()` may also bypass the wrapper.

Factors causing behavior to differ even with an unchanged JAR:

- Runtime flags enabling or disabling advice.
- Differing proxy-creation paths across environments.
- Differing interceptor chain configs and precedence orders.
- Callers accidentally holding the raw target instead of the proxy.
- Two proxies with the same responsibility wrapping each other, causing repeated advice execution.
- Runtime pointcuts with conditions on metadata or state.
- Different versions of the proxy-generating library or externally loaded policy configs.

Not every proxy can be toggled dynamically at will: if the handler reads config once at startup, changing config at runtime may have no effect.

**Proxies and weaving do not share the same coverage.** A bytecode engine can intercept method execution inside the target when the class is woven, whereas a typical proxy only sees calls passing through the wrapper. Support for `private`, `final`, `static`, constructors, field access, or exception-handler join points depends on the specific tool model. Do not conclude that "all AOP sees every method."

## 7. How Reproducible Builds and Reproducible Deployments Differ

### 7.1. Reproducible Inputs

Two builds use the same source commit, dependencies, and tools. That is only the **input condition**; outputs can still differ due to timestamps, file ordering, nondeterministic bytecode generation, or build metadata.

### 7.2. Byte-for-Byte Reproducibility

Two independent artifacts share the exact same byte sequence, hence identical SHA-256 hashes. Achieving this requires controlling:

1. Compiler/JDK name and version.
2. Compilation flags such as `--release` and debug info.
3. Encoding, line endings, generated sources, and generated resources.
4. Dependency versions/checksums and classpath/module path.
5. Weaver version, configuration, and transformation ordering.
6. Class files and assets included in the archive.
7. ZIP/JAR entry ordering and timestamps.
8. Manifest, module metadata, version strings, host paths, and build times.
9. Shading/relocation tools, compression, and signing.
10. Build caches and cleanliness of output directories.

**Matching hashes** prove the bytes of the two compared artifacts match, not that runtime configs match. **Differing hashes** do not automatically prove behavior differs; differing timestamps alone can alter the hash.

### 7.3. Reproducible Behavior at Deployment

Suppose an app JAR with hash H appears on two machines:

~~~text
Environment A:
  app.jar hash = H
  auditProxy.enabled = false

Environment B:
  app.jar hash = H
  auditProxy.enabled = true

Build bytes: identical
Audit behavior: different
~~~

Similarly, LTW with a different agent version or different class-loading order can change the set of classes actually instrumented. Therefore, deployment releases should attach a **tuple of app hash + runtime toolchain + AOP policy/configuration**, rather than just the app hash.

## 8. Controlling Build Determinism

| Input Group | What Must Be Pinned/Checked |
| --- | --- |
| Source | Commit, source generators, encoding, and line endings |
| Dependencies | Exact versions/checksums, no floating versions |
| JDK/compiler | Exact version, bytecode target, compilation flags |
| Weaver | Binary, policy, transformation order, module filters |
| Raw/woven boundary | No mixing of outputs between steps |
| Archive | Stable entry ordering, timestamps, manifest, resource processing |
| Generated metadata | Avoid current time, machine name, username, random UUIDs |
| Code signing | Sign final artifact; record signing process and timestamping |
| Build runner | Locale and OS/tool behavior when impactful |
| Tests | Compare final artifacts and run real integration tests |

You can aim for a **hermetic build**: every input affecting output is declared, without implicitly pulling latest dependencies or reading arbitrary files from the builder machine.

### Determinism Differs from Idempotence

- **Deterministic weaving:** identical inputs and conditions yield equivalent results under defined criteria.
- **Idempotent weaving:** re-applying adds no extra side effects/instrumentation beyond the contract.
- **Byte-for-byte reproducible:** final artifact bytes are identical.
- **Behavior reproducible:** identical deployment conditions yield equivalent advice behavior.

A deterministic weaver is not necessarily idempotent when fed woven output as input; a behaviorally idempotent weaver does not necessarily produce identical ZIP bytes if archive metadata differs.

## 9. Java 17 Example: Same JAR, Two AOP Modes via Proxy

A standalone example using JDK dynamic proxies to illustrate **the impact of runtime config on behavior**, not pretending to be a bytecode weaving example.

- `LedgerCore` is the business code.
- `auditProxy(...)` runs before/after audit logic, preserving original results and exceptions.
- `--audit` enables the proxy for the caller.
- The same source is compiled twice, packaged into JARs with pinned timestamps, and SHA-256 hashes are compared.
- The identical artifact is run once in plain mode and once in audit mode.

Create `PackagingAopDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class PackagingAopDemo {
    interface Ledger {
        String book(int units);
    }

    static final class LedgerCore implements Ledger {
        @Override
        public String book(int units) {
            if (units <= 0) {
                throw new IllegalArgumentException("units must be positive");
            }
            System.out.println("BUSINESS book");
            return "OK:" + units;
        }
    }

    static Ledger auditProxy(Ledger target) {
        return (Ledger) Proxy.newProxyInstance(
                Ledger.class.getClassLoader(),
                new Class<?>[]{Ledger.class},
                (proxy, method, args) -> {
                    System.out.println("AUDIT before " + method.getName());
                    try {
                        Object result = method.invoke(target, args);
                        System.out.println("AUDIT after " + method.getName());
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable original = wrapped.getCause();
                        System.out.println("AUDIT throwing "
                                + original.getClass().getSimpleName());
                        throw original;
                    }
                });
    }

    public static void main(String[] args) {
        boolean audit = args.length > 0 && "--audit".equals(args[0]);
        Ledger service = new LedgerCore();
        if (audit) {
            service = auditProxy(service);
        }
        System.out.println("MODE " + (audit ? "AUDIT" : "PLAIN"));
        System.out.println("RESULT " + service.book(2));
        try {
            service.book(0);
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER " + error.getMessage());
        }
    }
}
~~~

### 9.1. Compile and JAR Packaging Commands

In **Windows PowerShell**, from the directory containing `PackagingAopDemo.java`, run the following with JDK 17+:

~~~powershell
New-Item -ItemType Directory -Force out-a,out-b | Out-Null

javac --release 17 -encoding UTF-8 -g:none -d out-a PackagingAopDemo.java
if ($LASTEXITCODE -ne 0) { throw "Compile A failed" }

javac --release 17 -encoding UTF-8 -g:none -d out-b PackagingAopDemo.java
if ($LASTEXITCODE -ne 0) { throw "Compile B failed" }

jar --create --file app-a.jar --date=2022-01-01T00:00:00Z --main-class PackagingAopDemo -C out-a .
if ($LASTEXITCODE -ne 0) { throw "JAR A failed" }

jar --create --file app-b.jar --date=2022-01-01T00:00:00Z --main-class PackagingAopDemo -C out-b .
if ($LASTEXITCODE -ne 0) { throw "JAR B failed" }

$hashA = (Get-FileHash -Algorithm SHA256 app-a.jar).Hash
$hashB = (Get-FileHash -Algorithm SHA256 app-b.jar).Hash
if ($hashA -ne $hashB) { throw "JAR HASH MISMATCH" }
Write-Host "SHA256_EQUAL true"

java -jar app-a.jar
java -jar app-b.jar --audit
~~~

This example uses pinned source, two clean output directories, and the same build tools. The `jar --date` option was directly verified in the test environment; do not infer that using this option alone yields reproducible JARs for every project or JDK version. In real projects, the inputs listed in Section 8 must also be pinned.

Output verified during test execution:

~~~text
SHA256_EQUAL true
MODE PLAIN
BUSINESS book
RESULT OK:2
CALLER units must be positive
MODE AUDIT
AUDIT before book
BUSINESS book
AUDIT after book
RESULT OK:2
AUDIT before book
AUDIT throwing IllegalArgumentException
CALLER units must be positive
~~~

### 9.2. Result Analysis

**`SHA256_EQUAL true`:** in this specific experiment, both JARs have identical bytes. This checks the reproducibility of this recipe in the same environment, **not proving every weaver or other build pipeline is deterministic**.

**`MODE PLAIN`:** caller holds the original target without an audit wrapper. `book(2)` returns `OK:2`; `book(0)` throws `IllegalArgumentException` per contract.

**`MODE AUDIT`:** caller holds the proxy, so advice runs before/after on the success branch and logs the error on the exceptional branch. The handler unwraps `InvocationTargetException` so the caller still receives the original exception. Business logic is unchanged.

**Conclusion:** both artifacts were built with identical bytes, yet runtime arguments create **two advice modes**. This is a **runtime proxy** demo, not bytecode weaving; it demonstrates that reproducible builds and reproducible aspect behavior are not identical.

## 10. When Using Real Weaving, What Must the Pipeline Add?

If using real CTW/binary weaving, a conceptually sound pipeline:

~~~text
pinned source / dependencies / toolchain
             |
      compile to raw
             |
       weave with exact tool + policy
             |
    inspect/verify transformed class
             |
       package with normalized metadata
             |
       test on final woven artifact
             |
       hash / sign / publish
~~~

This is **workflow pseudocode**, not syntax of a specific weaver. Principles:

- **Do not sign an artifact and then modify bytecode** without updating integrity verification.
- **Do not test only on raw classes** and conclude the woven artifact behaves identically.
- **Do not feed woven output back into another weaving step** without a clear reweaving contract.
- **Do not record `raw.jar`'s hash** as if it were the instrumented artifact's hash.
- **Do not omit runtime support dependencies** needed by woven advice.

With LTW, the artifact may not contain injected code, yet deployment must include the agent/config and classloading tests; with proxies, deployment must include interceptor/wiring policies.

## 11. Uber-JARs, Shading, JAR Signing, and Multi-Release JARs

### 11.1. Dependencies and Uber-JARs

When bundling dependencies into one fat JAR, class files and resources from multiple sources can mix. If a library was already woven beforehand, an overarching weaving step might reprocess it or layer overlapping policies.

Therefore, track **whether input libraries are raw or woven**, and assign a clear owner for each instrumentation step. If multiple versions of the same class exist, enforce clear resolution rules.

### 11.2. Shading/Relocation

A relocation tool can rename packages/classes that pointcuts match against. Weaving before vs. after relocation can select different join point sets.

Tests must run on the **final artifact after relocation**, rather than relying on pointcuts that matched in the source tree.

### 11.3. Signing and Checksums

If an archive is signed before a tool rewrites class entries, signatures for altered entries may become invalid. All transformations must finish before signing the final release. With LTW, the JAR on disk may stay unchanged while **runtime-defined bytecode** undergoes transformation; therefore, trust policies are needed for both artifacts and agents.

### 11.4. Multi-Release JARs

A JAR can hold class variants under `META-INF/versions/...`. One JVM version may pick a different implementation from another. If only root classes are woven while versioned entries used on another JDK are skipped, AOP coverage can differ across environments. Test all supported JDKs against the final artifact.

## 12. Runtime Classloaders, Modules, and Agent Lifecycle

With LTW/instrumentation, two machines can differ in:

- Runtime JDK/JVM version.
- Classloader defining the class.
- Module exports/opens or access policies.
- Transformer registration order.
- Class loading order.
- Other co-running agents.
- State of classes defined before the agent installed.
- Failure policy when bytecode transformation fails.

If a bug appears only in production, do not jump to assuming the source differs. Compare the **app artifact hash** and **launch flags + agent/version/config** first, then observe load order and classloader identity.

For runtime agents, do not assume `-javaagent` being enabled means **every class** is woven. Verify that target classes fall within scope, classloading/transformers execute at the right time, and real join points produce the expected advice events.

## 13. What Should a Reproducible Release Record?

A useful release manifest:

| Field | Purpose |
| --- | --- |
| `applicationArtifactSha256` | Verifies bytes of the released JAR |
| `sourceRevision` | Identifies build source |
| `compilerJdkVersion` | Reproduces input bytecode |
| `dependencyLockAndChecksums` | Rules out silent dependency changes |
| `weaverVersion` / `agentVersion` | Reproduces instrumentation |
| `aspectPolicyVersion` | Pins the pointcut/advice set |
| `rawAndWovenArtifactIdentity` | Traces transformation |
| `jvmOptions` | Reproduces permissions/modules/classloading setup |
| `runtimeWiringVersion` | Reproduces proxy/interceptor graph |
| `integrationTestResult` | Proves behavior on the release artifact |
| `packageAndSigningMetadata` | Cross-checks integrity and release provenance |

An **SBOM** or provenance record helps track tools/dependencies, yet **does not prove pointcuts work**. Integration tests or sentinel join points in a production-equivalent environment are needed.

### Release Identity Is More Than a JAR Hash

A release can be modeled as a tuple:

~~~text
DeploymentIdentity = (
  applicationArtifactHash,
  runtimeJdk,
  weaverOrAgentVersion,
  pointcutPolicyVersion,
  jvmFlags,
  classloaderLayout,
  proxyRegistrationConfig
)
~~~

This list models AOP controls and does not yet include external business inputs like databases, external APIs, secrets, and networks. Still, it is far better than treating "rollback `app.jar`" as a complete rollback.

## 14. Rollback, Canary, and Cross-Environment Drift

### CTW/Binary Weaving

Rollback usually requires the exact **woven artifact** of the previous release. If the old version is compiled from raw source using a newer weaver, its bytecode may no longer match the old build; do not call that an exact rollback.

### LTW

Rolling back the app JAR without rolling back the agent/policy can leave new behavior active. A class loaded under the old transformer may not revert just because a config file changed; lifecycle usually requires a restart or a supported redefinition mechanism.

### Runtime Proxy

Roll back runtime config/handlers and ensure callers still receive the right proxies. The same application JAR with a different `auditEnabled` policy can exhibit different AOP behavior; do not treat matching application checksums as confirming rollout completion.

### Canary/Staging

Canary testing meaningfully validates AOP only when **agent, flags, config, call paths, and artifact version** match production goals. Avoid disabling weaving in staging while enabling it in production and then treating staging as proof that all join points are sound.

### Drift Symptoms

| Symptom | What to Check |
| --- | --- |
| Audit missing on one node | Proxy bypass, agent failed to start, pointcut didn't match |
| Audit appears twice | Double weaving, nested proxies, overlapping pointcuts |
| JAR hash differs despite unchanged source | Timestamps, metadata, file order, compiler/weaver |
| JAR hash matches yet traces differ | Agent, policy, classloader, runtime flags |
| Startup fails on one JVM | Bytecode verifier, module/classfile compatibility |
| Rollback fails to restore behavior | Runtime config/agent/proxy graph not rolled back |
| Adding shading makes advice vanish | Name-based pointcut no longer matches |
| Advice only runs after restart | Class load timing or startup-only config |

## 15. Three-Layer Testing Strategy

### Layer A — Build Reproducibility Tests

1. Clean-build the same source in **two independent workspaces**.
2. Pin compiler, dependencies, weaver, and configuration flags.
3. Normalize JAR/ZIP metadata, resource ordering, and generated files.
4. Compare SHA-256 of the **final artifact**.
5. If they differ, compare archive entries, manifest, class bytes, and transform logs to find the root cause.
6. Never manually patch output artifacts to "match hashes" while ignoring the cause.

### Layer B — AOP Behavior Tests

1. A selected join point executes advice the exact right number of times.
2. Unselected join points emit no events.
3. Observation advice preserves return values and original exceptions.
4. Verify ordering of multiple advice.
5. Test overloads, generics/bridges if relevant, and call vs. execution.
6. Test self-invocation and direct calls bypassing proxies.
7. With retries/caching, count actual target executions.
8. With LTW, test class loading and agent startup.

### Layer C — Deployment Tests

1. Run the final artifact under actual release JVM/agent/config.
2. Test canary, restart, and rollback across the full deployment tuple.
3. Check failure paths when the agent is missing, classes are unwoven, or pointcuts miss.
4. Evaluate fail-open/fail-closed if instrumentation backs mandatory policies.
5. Measure performance and overhead under representative load.
6. Verify no sensitive data is written to logs/metrics when advice is added.

**A unit test calling an advice method directly does not prove the weaver/proxy triggers advice at real join points.** Likewise, matching JAR hashes do not prove the runtime object graph creates proxies properly.

## 16. Diagnostic Scenarios

**Scenario A — same source, different JAR hash:** source is unchanged yet two machines have different JDK/manifest timestamps. Pin the toolchain and normalize packaging. If bytecode weaving is involved, check weaver version and transformation order too. Different hashes do not automatically mean advice is wrong.

**Scenario B — same JAR, different audit logs:** one machine passes `--audit`, another does not. This is runtime policy drift, not a reproducible build bug. The Java 17 demo demonstrates this.

**Scenario C — a woven JAR gets woven again after packaging:** enforce the raw/woven boundary and assign a single weaving owner. Do not assume every weaver rejects double weaving.

**Scenario D — LTW misses classes:** classes loaded before transformer registration, or out-of-scope classloaders/modules. Fix startup/agent config and test on the real deployment rather than merely re-copying the JAR.

**Scenario E — signer runs before weaver:** final JAR has class entries modified after signing. Sign after all transformations and verify release integrity.

**Scenario F — same woven artifact, one node runs a different JDK:** check module/classfile compatibility, multi-release JAR variants, and runtime dependencies. Artifact identity does not eliminate runtime requirements.

## 17. Common Mistakes

1. **"CTW means advice runs at compile time."** No: only composition happens at build time; advice still executes at runtime join points.
2. **"LTW is a proxy."** No: one transforms classes at load time, the other may only route through a wrapper.
3. **"Identical JAR hashes mean identical AOP behavior."** Not if runtime agents, flags, classloaders, or proxy policies differ.
4. **"Identical source guarantees bit-for-bit reproducibility."** Not if timestamps, metadata, generated files, or toolchains differ.
5. **"A changed hash proves business logic changed."** Not necessarily; altering packaging metadata also changes checksums.
6. **"Raw and woven classes can share one folder without distinction."** Easily causes re-weaving and irreproducible builds.
7. **"Signing a JAR then modifying bytecode is fine."** Modifying class entries can break signatures.
8. **"With an agent present, every class is instrumented."** Scope, classloaders, load order, and capabilities must be verified.
9. **"Disabling the agent reverts loaded classes to original bytecode."** No general guarantee.
10. **"Proxies see all self-invocations and private methods."** False in many standard proxy models.
11. **"Shading doesn't affect pointcuts."** Renaming classes can alter matching.
12. **"One passing advice test is enough."** Test the real artifact and real call paths.
13. **"Only `javac` needs pinning."** Weaver, dependencies, config, and packaging/signing also affect bytes.
14. **"Running a weaver twice always produces double advice."** Depends on the tool and how it handles woven input.
15. **"Benchmarks on raw JAR represent woven JAR."** Not when advice incurs runtime cost.
16. **"Rolling back the JAR rolls back all of AOP."** Runtime agents/proxy policies may remain on another version.

## 18. Self-Check Questions

**Question 1.** Static weaving finishes before the app runs. Does advice still run at runtime?  
**Answer:** Yes. Weaving is composition work; advice executes when join points run.

**Question 2.** Why should binary weaving separate raw and woven folders?  
**Answer:** To trace inputs/outputs, prevent unintended double weaving, and produce clean, reproducible builds.

**Question 3.** Why can two machines running the same `app.jar` produce different audit output?  
**Answer:** Runtime flags, proxy registration, agents, configs, or classloading may differ.

**Question 4.** If two JARs have different hashes, does their behavior definitely differ?  
**Answer:** No; differing metadata or timestamps also change bytes. Test behavior directly.

**Question 5.** Can you alter a JAR signature after weaving?  
**Answer:** Sign the final artifact after all transformation steps; do not modify signed entries and trust integrity remains valid.

**Question 6.** Why is `jar --date` insufficient to guarantee project-wide reproducible builds?  
**Answer:** JDK/compiler, dependencies, file ordering, generated metadata, weaver, and many other factors also matter.

**Question 7.** If an LTW agent runs after a class is defined, what can happen?  
**Answer:** The class may not be woven by normal load-time mechanisms; evaluate retransformation or startup ordering separately.

**Question 8.** When rolling back an LTW deployment, is rolling back just the JAR enough?  
**Answer:** No. Synchronize the agent, aspect config, JVM options, and related classload lifecycles.

**Question 9.** What does the Java demo running `PLAIN` and `AUDIT` from two JARs with identical checksums prove?  
**Answer:** Artifact bytes are identical, yet runtime proxy policies create differences in AOP behavior.

**Question 10.** What complements hash evidence when verifying AOP?  
**Answer:** Integration tests on the final artifact verifying pointcuts match properly, advice runs the right number of times, and results/exceptions remain within contract.

## 19. Summary

**Different weaving timings impose different packaging, deployment, and reproducibility requirements.** CTW and binary weaving typically bake behavior into transformed artifacts; LTW shifts composition into the class-loading lifecycle; runtime proxies/interceptors apply advice on wrapper call paths without modifying target bytecode.

For **reproducible builds**, pin source, JDK, dependencies, weaver, policy, transformation order, and packaging metadata, then hash/sign the final artifact. For **reproducible deployments**, also align agent/runtime config, classloaders, flags, proxy registration, and actual call paths. Two complementary forms of evidence are **artifact provenance/checksums** and **integration tests of advice behavior**. When both are thoroughly managed, AOP can be released, audited, canaried, and rolled back predictably instead of assuming unchanging source code is enough.
