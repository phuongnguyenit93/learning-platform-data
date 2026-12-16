# Distinguishing Computation Caches from Issue-Ignoring Baselines

In the **Analysis Optimization** chapter of module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, two concepts may coexist in a Java pipeline yet solve **two completely different problems**:

- **Computation cache** avoids **re-executing expensive analysis when relevant inputs have not changed**. Its value lies in performance and reusing intermediate data or computed results.
- **Finding baseline** (*known-issues baseline*) is **a recorded set of findings known at a reference point**, separating **existing** warnings from **new** ones so quality policies can be phased in gradually.

When a cache works properly, a bug warning still **appears in the analysis results restored from cache**. When a baseline matches a warning, that warning may still **exist in the program**, yet the quality gate may choose not to treat it as a *new* violation. The two mechanisms differ in **inputs, identification keys, validity conditions, lifetimes, correctness semantics, and governance responsibilities**.

This lesson frames this distinction in Java source/bytecode static analysis: ASTs, CFGs, data flow, points-to, abstract interpretation, fixed points, taint, nullness, method summaries, false positives/false negatives, and operating tools in **IDEs, Gradle/Maven builds, and CI**.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately define **computation cache**, **incremental analysis**, **finding baseline**, **suppression**, and **risk acceptance**.
2. Explain why **a cache hit does not mean zero findings**, and **a baseline match does not mean a finding was fixed**.
3. Distinguish a **cache key** from a **finding fingerprint**; identify which data affects each.
4. Identify cache layers: tokens/AST, bytecode/IR, call graph, points-to, method summaries, worklist/fixed points, and checker results.
5. Design **invalidation** rules when sources, dependencies, JDK, rule config, or library models change.
6. Select a sound incremental strategy for multi-module Java projects with caller/callee relationships and interprocedural data flow.
7. Design quality gates using baselines while preserving cached results and scan completeness status.
8. Analyze scenarios involving stale caches, improper baseline expansion, fingerprint collisions, false positives/false negatives, and missing scope.
9. Interpret CI outputs reporting **cache hit rate, current findings, baselined findings, new findings, suppressed, and tool completed**.
10. Run a Java simulation demonstrating analysis caching vs. baseline comparison, along with practice exercises.

## 2. Two Different Questions

Start with two distinct questions:

**The cache asks:** “Given unchanged inputs to this computation, can we **reuse the previously computed output** instead of running the analyzer?”

**The baseline asks:** “Does a finding in the **current results** match a known finding from the reference point, so policy classifies it as **existing** or **new**?”

| Dimension | Computation cache | Finding baseline |
|---|---|---|
| Goal | Reduce time/CPU/I/O | Manage backlog and gate new findings |
| Primary input | Source, bytecode, dependencies, rule config, tool version, assumptions | List of finding identities at a reference point |
| Key/identity | Cache key of a computation and context | Fingerprint/identity of a finding |
| Output | AST, summaries, call graph, facts, or full results | Existing/new classification, sometimes quality-gate exemption |
| Hit/match event | Reuses valid computed data | Recognizes a pre-existing finding |
| Can make scanner faster? | Yes, if caching and invalidation are sound | Not directly |
| Can carry backlog across CI runs? | Preserves results only; does not approve backlog | Yes, per baseline/gate policy |
| Proves bug is fixed? | No | No |
| Can cause false negatives if wrong? | Yes, if serving stale data or missing dependencies in key | Yes, if policy hides a new finding via faulty matching |
| Is it risk acceptance? | No | No |
| Required disclosures | Cache hits/misses, validity, restored results | New/existing/missing findings, baseline reference |

“Ignoring violations” in a baseline context usually refers to **not blocking a merge on old findings**, not removing them from the program or proving them harmless.

## 3. Quick Example: Same Bug, Two Mechanisms

Suppose a repository contains Java code:

~~~java
static int unsafeLength(String value) {
    return value.length();
}
~~~

A nullness rule can report `POSSIBLE_NULL_DEREFERENCE` if callers may pass `null`.

First scan:

~~~text
Analyzer executed: YES
Cache status: MISS
Findings returned: [NULL_DEREF at unsafeLength]
Baseline matched: 1
New findings: 0
Gate: PASS under new-findings-only policy
~~~

Second scan with **identical relevant inputs**:

~~~text
Analyzer executed: NO, valid cached result restored
Cache status: HIT
Findings returned: [NULL_DEREF at unsafeLength]
Baseline matched: 1
New findings: 0
Gate: PASS under same policy
~~~

In both runs, **the warning has not vanished**. Caching only changed how the results were obtained. The baseline only changed **how the gate classified the warning**.

Now fix the code with a guard:

~~~java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

A proper cache must **invalidate affected results**. Rescanning may no longer emit this finding. The baseline still keeps the historical record, yet an unmatched historical record **does not by itself prove the bug was fixed** if the scan failed to complete or changed scope.

## 4. Pipeline Diagram: Caching Precedes Results, Baselining Follows Results

~~~mermaid
flowchart TD
    A["Source / bytecode / deps / config"] --> B["Compute valid cache key"]
    B --> C{"Reusable cache entry?"}
    C -->|Yes| D["Restore analysis facts / findings"]
    C -->|No| E["Run analysis"]
    E --> F["Write versioned cache entry"]
    F --> G["Current findings + metadata"]
    D --> G
    G --> H["Normalize findings"]
    H --> I["Match baseline fingerprints"]
    I --> J["New / existing / unresolved"]
    J --> K["Apply suppressions and gate policy"]
    K --> L["CI PASS / FAIL / INCOMPLETE"]
~~~

In the diagram, caching is an **internal or near-engine optimization**, whereas baselining is a **post-result policy/comparison step**. Real tools may apply suppressions before baselining or cache only at the task level; exact ordering varies by product. The conceptual invariant is **never use a baseline to decide whether an AST/bytecode summary is still valid**, and **never infer risk acceptance from a cache hit**.

### 4.1. Cases That Must Be Kept Separate

- Changing **only baseline policy**: may skip re-running the analyzer if facts/results are still valid; **must recompute new/existing/gate status**.
- Changing **program code**: may require invalidation and reanalysis; the baseline must not silently treat a new finding as old.
- Changing **rule implementation**: cached findings from the old rule may be invalid even when source did not change.
- Changing **class dependencies**: analyzing a method with unchanged source may still need to re-run because callees, overloads, annotations, or dispatch changed.
- **CI restores cache successfully** yet cannot read the report: this is an output/pipeline failure, not proof of “no findings.”

## 5. At Which Layers Can Caching Live?

| Cache layer | Stored values | Inputs to track |
|---|---|---|
| Token/parse cache | Token streams, ASTs | Source bytes, parser options, Java language level |
| Compiler symbol/type cache | Resolved types and symbols | ASTs, classpath/module path, APIs, compiler/JDK config |
| Bytecode/IR cache | CFGs/IR for `.class` | Bytecode bytes, decoder/IR version, class hierarchy if involved |
| CFG/data-flow cache | Transfer facts, reaching definitions, liveness | Method body, abstract domain, call/heap effects |
| Method summary cache | Pre/postconditions, return nullness/taint, heap effects | Callee code, reachable dependencies, context, rule/domain config |
| Points-to/call-graph cache | Abstract objects and call targets | Allocation sites, class hierarchy, dynamic call models |
| Fixed-point/SCC cache | Stable abstract states, summaries | Dependency graph and all relevant assumptions |
| Full analyzer-result cache | Findings and metadata | Full analysis inputs + tool/ruleset versions |
| Build/task cache | Task outputs/report artifacts | Declared task inputs/outputs, toolchain, influential environment |
| CI artifact cache | Reused reports or build artifacts | Identity/content digests and provenance |

A parse-layer cache hit **does not necessarily** allow reusing taint results or call graphs. Those stages have broader dependencies.

### 5.1. Memoization and Incremental Analysis

**Memoization** stores the outcome of a deterministic computation from its inputs, e.g. `parse(sourceHash, grammarVersion)` or `summary(method, context, dependencies)`.

**Incremental analysis** determines which parts of the program and facts are affected by a change and recomputes only those parts. Incremental analysis can use caches, yet is not equivalent to “having a map storing results.”

For example, editing method `A` may require reparsing only `A`, yet methods **calling A** may need nullness/taint re-evaluation if `A`'s return summary changed. Proper optimization requires **tracking dependency relationships**, not just checking whether a file's source changed.

## 6. Cache Keys: Must Cover Every Input That Affects Results

A logical cache key can be written as:

\[
K = H(\text{source or bytecode},\ \text{dependencies},\ \text{tool version},\ \text{ruleset},\ \text{configuration},\ \text{analysis model})
\]

This is a **conceptual model**, not a built-in formula in every analyzer. Depending on the cache layer, it may also need:

- Compiler flags, source/target level, runtime/JDK APIs;
- Classpath and **versions/hashes of dependency JARs**, not just package names;
- Annotation processors and generated sources;
- Abstract domain, sensitivity, widening/narrowing parameters;
- Points-to models, taint source/sink/sanitizer definitions;
- Method contexts or call-string/receiver contexts;
- Platform semantics and OS-specific behavior if rules depend on them;
- Environment variables, config files, or external models actually consumed;
- Analyzer database/schema versions and serialization formats;
- A way to distinguish analysis units/source sets/modules.

A **sufficient cache key** must distinguish two computations whenever inputs **can change the output**. Omitting a factor can cause **false cache hits** and serve stale results.

### 6.1. Distinguishing Content Hash and mtime

- **mtime** reflects file modification time, which can stay preserved during copies/restores or shift during syncs.
- **Content hash** reflects bytes, yet alone lacks JDK/ruleset/dependency graph info.
- **Semantic hash** can ignore property-neutral edits, yet requires safe definition/analysis.
- **Artifact digest** ties reports to exact binaries, yet does not guarantee identical analysis configs.

No single key fits every cache layer. Hashing one `.java` file suffices for a simple parser, yet **is insufficient** for interprocedural taint analysis when callers/callees and library models change.

## 7. Cache Invalidation: Missing One Dependency Can Break the Conclusion

Suppose:

~~~java
// Library.java
static String value() {
    return "ready";
}

// Client.java
static int use() {
    return Library.value().length();
}
~~~

A checker infers `Library.value()` returns non-null, so `Client.use()` is safe. Later the library changes to:

~~~java
static String value() {
    return null;
}
~~~

`Client.java` **did not change**, yet the earlier conclusion is no longer true. Using only `hash(Client.java)` as the cache key for `Client.use`'s findings/results can miss a real bug.

### 7.1. Propagating Invalidation

~~~mermaid
flowchart TD
    L["Library.value changed"] --> S["Invalidate Library.value summary"]
    S --> U["Re-evaluate Client.use"]
    U --> C{"Client summary changed?"}
    C -->|Yes| P["Invalidate affected callers"]
    C -->|No| K["Other callers may remain reusable"]
~~~

An efficient incremental analyzer can **recompute the callee**, compare old and new summaries, and propagate only when information affecting callers changed. However, “summary unchanged” must be computed for the **exact domain and property**; never compare just the final message string.

### 7.2. Dependency Changes Are Not Only Source Changes

Other changes also require appropriate invalidation:

| Change | Why previous results may become invalid? |
|---|---|
| Callee adds `return null` | Return nullness changes |
| Interface adds implementation | Call graph/points-to targets change |
| Library changes overload or annotation | Symbol resolution/contracts change |
| Sanitizer model changes | Taint flows may appear/disappear |
| JDK upgrade | API semantics/bytecode/toolchain may differ |
| Config enables new rule | Old finding caches do not cover new rule |
| Excluded module re-added to scope | Additional code/paths need inspection |
| Generated source changes | Class declarations/calls change |
| Taint entry points change | Source propagation differs |
| Timeout budget changes | Prior partial results cannot default to complete |
| Analysis sensitivity increases | Old facts may be too coarse or lack context |

**Baseline changes**, by contrast, do not alter what `Library.value` returns. Baselines affect post-analysis finding classification, not Java semantics.

## 8. Soundness of Incremental Analysis

A static analysis sound for property `P` uses abstract states `A` over-approximating all reachable concrete states:

\[
Reach(P,E) \subseteq \gamma(A)
\]

When reusing old state, the system must ensure it still covers **all valid runtime states under the new program and environment**. If a dependency changes without invalidating the cache, that inclusion may no longer hold.

### 8.1. False Negatives from Stale Caches

For example, a callee previously returned non-null and can now return null. The stale caller cache holds `NON_NULL` while the new concrete state includes `NULL`. The analyzer may **fail to report a real null dereference**. This is a false negative originating in **reuse infrastructure**, not a missing rule.

### 8.2. False Positives from Mismatched Reuse

If code fixed a bug yet the analyzer serves findings/reports from an old commit, CI continues showing a vanished warning. That is a spurious signal from **cache/artifact staleness**. Never suppress a finding as an abstract-interpretation false positive before verifying **input/provenance**.

### 8.3. Not Every Cache Is Proven Sound

Some tools use heuristic invalidation for speed, an acceptable trade-off in certain IDE modes. Incomplete preview/incremental outputs may require **full scans in CI** or completeness-guaranteed modes before gating. Never assume a product's cache is sound without supporting documentation/evidence.

## 9. Cached Intermediate Facts vs. Cached Final Findings

Suppose an analyzer maintains three layers:

~~~text
AST cache:
    parse result of Service.java

Method-summary cache:
    return nullness of Service.lookup()

Findings cache:
    list of rule violations in App.main()
~~~

When editing a source comment without changing method semantics:

- AST cache may reparse by exact bytes if keyed on source hash;
- Summary cache **may** reuse if the tool proves semantic dependencies stayed unchanged;
- Finding locations may **shift lines**, so cached findings with stale positions must be updated or invalidated.

When changing the compiler JDK while keeping sources:

- AST parsing may stay equivalent if grammar/config did not change;
- Resolved symbols may change because APIs/libraries changed;
- Generated bytecode may differ;
- Report fingerprints or source mappings may change.

### 9.1. Do Not Mix Cache Data Across Two Engine Versions

If a method summary was serialized by analyzer v1, engine v2 must not blindly assume it understands all field semantics. Caches may need **format/schema versions**, tool versions, abstract-domain versions, and verified migrations; otherwise **cache miss and recompute**.

### 9.2. Result Caches Must Still Return Complete Findings

A scanner's cache can hold the full findings list. On a valid cache hit, **that list must be restored**, never turned into an empty array merely because the tool skipped re-execution. CI reports should distinguish:

~~~text
Analysis status: COMPLETE_USING_VALID_CACHE
Findings restored: 12
Cache hit: true
Baseline matched: 10
New findings: 2
Gate: FAIL
~~~

“Analyzer task did not re-run” does not mean “unchecked” if the system has **valid reuse evidence**. Neither does it mean trustworthy if cache keys/provenance are missing or outputs are corrupted.

## 10. A Baseline Is a Finding Comparison Reference, Not a Cache

A **finding baseline** records findings present at a reference point. On subsequent runs, the system compares current findings against that set.

Initial reference point:

~~~text
Baseline B:
  SQL_INJECTION at Repository.query
  NULL_DEREF at Service.process
  RESOURCE_LEAK at Loader.read
~~~

Later scan:

~~~text
Current F:
  SQL_INJECTION at Repository.query
  NULL_DEREF at Service.process
  UNSAFE_CAST at Adapter.convert
~~~

With accurate matching:

~~~text
Existing = 2
New = 1 (UNSAFE_CAST)
Baseline-only = 1 (RESOURCE_LEAK no longer matched)
~~~

A quality gate blocking new findings can report FAIL due to `UNSAFE_CAST`, even though the current total remains 3.

### 10.1. No Longer Matching Does Not Prove Fixed

An old finding may disappear from a report because:

- Code was actually fixed;
- The module was excluded from scope;
- The rule was disabled or severity policy changed;
- A tool upgrade changed fingerprints;
- The scanner timed out or ran partially;
- Reports used an old/wrong artifact version;
- A new suppression hid the finding from output.

Therefore label it **absent / not matched in current scan** until remediation evidence exists. Never infer “fixed” from set difference alone.

### 10.2. Baselines Can Contain Real Bugs

A real SQL injection inside a baseline remains a real risk. It may be managed as backlog per policy, yet a baseline **never replaces** a code fix, security review, or risk-acceptance approval. New findings should not be added to a baseline just to turn CI green.

## 11. Cache Keys Differ from Finding Fingerprints

Both identifiers look similar because both can use hashes, yet they answer different questions.

**Cache key:** “Is the output of **computation X** still valid given current inputs?”

**Finding fingerprint:** “Does **finding Y** today correspond to an existing record in the baseline?”

| Change | Cache key likely changes? | Finding fingerprint likely changes? |
|---|---|---|
| Add buggy path to source | Yes, if affecting analysis | May create a new finding |
| Add comment shifting lines | Byte-keyed parse cache may MISS | Code-context fingerprint may still match |
| Enable a new rule | Rule output caches must change | Adds new finding ID |
| Dependency JAR changes behavior | Summary/caller caches must invalidate | Finding may stay or change |
| Edit baseline file | Raw analysis cache need not change | Matching/gate changes, not finding identity |
| Rename class/method | Depends on cache layer | Symbol-based fingerprint may change |
| Upgrade analyzer version | Cache schema/semantics may change | Rule ID or identity algorithm may change |

### 11.1. Never Swap Keys

Using the **entire source tree's** cache key as a finding fingerprint would turn every finding “new” whenever a single comment changed.

Using an old finding's fingerprint as an **analysis-result cache key** could let the analyzer reuse results after sources/dependencies changed as long as location/rule looked the same—missing new bugs.

Using the same SHA-256 algorithm does not equate two keys: **what is hashed and validity conditions** are what decide.

### 11.2. Fingerprints Fail in Two Directions

- **False non-match:** same bug shifted lines/symbols, baseline treats it as new.
- **False match:** a different bug in the same file/rule is mistaken for an old one, slipping past the gate.
- **Hash collision:** two distinct inputs yield the same digest; distinguish from semantic collisions caused by overly coarse identity choices.
- **Cross-tool collision:** Checkstyle and SpotBugs might share similar IDs for different properties.

Matching should include rule/tool namespaces, algorithm versions, code context, and review mechanisms. Never rely solely on `path+line` for all finding types.

## 12. Baselines, Suppressions, and Risk Acceptance Also Differ

| Mechanism | Purpose | Can hide findings? | Fixes the bug? |
|---|---|---|---|
| Cache | Reuse computed results | **Should not**; valid findings must be returned | No |
| Baseline | Distinguish existing/new | Can exempt existing from gate, yet should disclose | No |
| Suppression | Do not report/block at rule or site | Yes, per tool and scope | No |
| Risk acceptance | Formally accept residual risk under authority | Not implicitly; requires policy integration | No |
| Remediation | Eliminate root cause of bug | Finding may disappear after reanalysis | Potentially, if fixed properly |

A bug in module `legacy` can simultaneously be:

- Detected from cached results;
- Matched against the baseline as existing;
- Suppressed in an IDE inspection;
- Covered by a time-bounded risk acceptance record;
- Still **unfixed**.

Hence **technical status**, **baseline classification**, **suppression**, and **governance** must be reported separately. A platform's `accepted` label cannot be inferred from a cache HIT flag.

## 13. Change Scenarios and Expected Outcomes

| Scenario | Appropriate cache behavior | Appropriate baseline/gate behavior |
|---|---|---|
| Re-run with unchanged inputs | HIT if entry remains valid | All findings still returned; matching unchanged |
| Add bug to source | MISS/invalidate affected facts | New bug must be evaluated as NEW |
| Fix old bug | Recompute relevant parts | Finding should disappear from current |
| Edit baseline file only | Reuse raw analysis if policy-independent | Must re-match and recompute gate |
| Upgrade analyzer/ruleset | Invalidate affected caches | Perform versioned/migrated comparison |
| Upgrade dependency JAR | Invalidate affected interprocedural results | May produce new findings in callers |
| Rename method or move file | Context-dependent caching | Fingerprints must account for moves/renames |
| Scanner timeout | Never cache partial as complete | Gate must reflect partial/unknown |
| Corrupted cache entry | Reject, recompute | Never turn into 0 findings |
| Restore from another branch | Reuse only if keys and trust policy prove equivalence | Apply target branch's own baseline |
| Edit suppression | Raw findings reusable if unfiltered | Reapply filtering/policy |

### 13.1. Cache Boundaries Determine Key Dependencies

Logical description:

~~~text
analysisResult = analyze(program, toolConfig, environment)
newFindings = compare(analysisResult.findings, baseline, policy)
~~~

Caches for `analyze` **need not** include the baseline in their key because baselines do not alter source/bytecode semantics.

However, if a cache stores the **final quality-gate outcome**, its key **must** include the baseline and policy. Otherwise, changing the baseline yet reusing an old `gate=PASS` is wrong. Likewise, changing suppression thresholds may not require recomputing CFGs yet requires recomputing policy outcomes.

## 14. Incremental Analysis Using a Dependency Graph

Suppose:

~~~text
Controller.handle
  -> Service.lookup
      -> Repository.find
          -> Driver.execute
~~~

When `Repository.find` changes:

1. Reanalyze modified code;
2. Determine if `Repository.find`'s summary changed in return nullness, taint, or heap effects;
3. If changed, re-evaluate `Service.lookup` and dependent callers;
4. If `Service.lookup`'s summary changed, re-evaluate `Controller.handle`;
5. Unaffected units can be reused.

### 14.1. Fixed Points and Loops

A CFG analysis typically uses equations of the form:

\[
OUT[n]=F_n(IN[n])
\]

\[
IN[n]=\bigsqcup_{p\in pred(n)}OUT[p]
\]

When a transfer function or predecessor set changes, cached data-flow facts of affected nodes must update. With loops, worklist iteration may need to run to a **new fixed point** rather than updating a single instruction.

In recursive call graphs, methods may belong to the same **strongly connected component (SCC)**. One changed summary can trigger recomputing the entire SCC until summary states stabilize.

### 14.2. Illustrative Pseudocode

~~~text
changed = detectAffectedUnits(oldInputs, newInputs)
worklist = invalidate(changed, dependencyGraph)

while worklist not empty:
    unit = remove(worklist)
    newSummary = analyze(unit, currentDependencies)
    if newSummary != oldSummary(unit):
        store(newSummary)
        enqueueDependents(unit)
    else:
        markValid(unit)

currentFindings = extractFindings(validState)
gate = compareAndEvaluate(currentFindings, baseline, policy)
~~~

Real algorithms must also handle heap aliasing, dynamic call targets, context sensitivity, widening/narrowing, and exceptions. The pseudocode illustrates the principle: **cache invalidation stems from semantic dependencies**, whereas baselining applies only once valid current findings exist.

### 14.3. Both Adding and Removing Facts Matter

If a callee previously could return null and after refactoring is always non-null, only **adding** new facts without retracting old facts will continue emitting false positives.

If a callee previously was non-null and can now return null, failing to update cached caller summaries causes false negatives.

Sound incremental mechanisms must support changes that **widen or narrow abstract state sets**, rather than monotonically accumulating facts forever.

## 15. Runnable Java Example: Cache Keeps Findings, Baseline Changes Classification Only

Create `CacheVsBaselineDemo.java`. This is an **educational simulation**, not reading real ASTs/CFGs or bytecode. The “analyzer” takes a source string and searches for symbolic bug markers; caching is keyed by **source, ruleset, and analyzer version**. Afterward, an independent baseline classifies returned findings.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class CacheVsBaselineDemo {
    private static final String ANALYZER_VERSION = "demo-v1";

    // Cache analysis results, not baseline decisions.
    private static final Map<String, List<String>> CACHE =
        new HashMap<>();
    private static int analyzerRuns;

    static String sha256(String value)
            throws NoSuchAlgorithmException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest =
            md.digest(value.getBytes(StandardCharsets.UTF_8));
        StringBuilder text = new StringBuilder();

        for (byte item : digest) {
            int unsigned = item & 0xff;
            String hex = Integer.toHexString(unsigned);
            if (hex.length() == 1) {
                text.append('0');
            }
            text.append(hex);
        }
        return text.toString();
    }

    static final class Scan {
        final boolean cacheHit;
        final List<String> findings;

        Scan(boolean cacheHit, List<String> findings) {
            this.cacheHit = cacheHit;
            this.findings = findings;
        }
    }

    static Scan scan(String source, String rules)
            throws NoSuchAlgorithmException {
        // Length-prefix fields to avoid ambiguous concatenation.
        String keyMaterial =
            ANALYZER_VERSION.length() + ":" + ANALYZER_VERSION
            + rules.length() + ":" + rules
            + source.length() + ":" + source;
        String key = sha256(keyMaterial);

        List<String> previous = CACHE.get(key);
        if (previous != null) {
            return new Scan(true, previous);
        }

        analyzerRuns++;
        List<String> findings = new ArrayList<>();

        // Teaching markers, NOT actual static-analysis rules.
        if (rules.contains("SQL_RULE")
                && source.contains("RAW_SQL")) {
            findings.add("SQL_INJECTION:Repository.query");
        }
        if (rules.contains("LEAK_RULE")
                && source.contains("OPEN_WITHOUT_CLOSE")) {
            findings.add("RESOURCE_LEAK:Loader.load");
        }

        List<String> result = List.copyOf(findings);
        CACHE.put(key, result);
        return new Scan(false, result);
    }

    static void report(String label, String source,
            String rules, Set<String> baseline)
            throws NoSuchAlgorithmException {
        Scan result = scan(source, rules);
        int existing = 0;
        int fresh = 0;

        for (String finding : result.findings) {
            if (baseline.contains(finding)) {
                existing++;
            } else {
                fresh++;
            }
        }

        System.out.printf(
            "%s | cache=%s | total=%d | existing=%d"
                + " | new=%d | analyzerRuns=%d%n",
            label,
            result.cacheHit ? "HIT" : "MISS",
            result.findings.size(),
            existing,
            fresh,
            analyzerRuns);
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        String rules = "SQL_RULE,LEAK_RULE";
        String sourceV1 = "RAW_SQL";
        String sourceV2 = "RAW_SQL OPEN_WITHOUT_CLOSE";

        Set<String> baseline = new HashSet<>(
            Set.of("SQL_INJECTION:Repository.query"));

        report("v1-first", sourceV1, rules, baseline);
        report("v1-repeat", sourceV1, rules, baseline);
        report("v2-new-bug", sourceV2, rules, baseline);

        // Deliberately show what baseline expansion does.
        // NOT a recommendation to bypass a new finding!
        baseline.add("RESOURCE_LEAK:Loader.load");
        report("v2-baseline-changed",
            sourceV2, rules, baseline);

        report("v2-rules-changed",
            sourceV2, "SQL_RULE", baseline);
    }
}
~~~

Compile and run on JDK 11+:

~~~bash
javac CacheVsBaselineDemo.java
java CacheVsBaselineDemo
~~~

Expected output:

~~~text
v1-first | cache=MISS | total=1 | existing=1 | new=0 | analyzerRuns=1
v1-repeat | cache=HIT | total=1 | existing=1 | new=0 | analyzerRuns=1
v2-new-bug | cache=MISS | total=2 | existing=1 | new=1 | analyzerRuns=2
v2-baseline-changed | cache=HIT | total=2 | existing=2 | new=0 | analyzerRuns=2
v2-rules-changed | cache=MISS | total=1 | existing=1 | new=0 | analyzerRuns=3
~~~

### 15.1. Reading Each Row

**Row 1:** source v1 is absent from cache → analyzer runs, returns 1 finding; it matches the baseline.

**Row 2:** source, ruleset, and version unchanged → cache HIT. **The finding is still present**; only `analyzerRuns` stays flat.

**Row 3:** adding `OPEN_WITHOUT_CLOSE` → new key, cache MISS; 2 findings total and 1 NEW finding.

**Row 4:** identical source/rules while adding the resource-leak identity to baseline → cache HIT still returns **all 2 findings**; `new` drops from 1 to 0 due to **policy change**, not safer code. This deliberately demonstrates the effect and **is not a recommendation to baseline new bugs to pass CI**.

**Row 5:** changing ruleset to only `SQL_RULE` → different key, cache MISS; finding count drops due to **rule scope**, not because the runtime resource leak vanished.

### 15.2. Limitations of the Example

- Toy rules merely match strings, without analyzing real CFGs, call graphs, abstract interpretation, nullness, or taint.
- Keys include only inputs used by the toy rules; real Java analyzers require classpath, JDK, dependency versions, summaries, and influential configurations.
- Marker-fixed finding identities would collide if a rule fired multiple times; do not use as production fingerprints.
- The cache is an in-memory map lacking serialization, expiration, concurrency control, or remote integrity.
- Updating the baseline inside `main` **serves strictly to illustrate independence** between analysis results and gating.
- Adding `@SuppressWarnings` or baselining does not change runtime logic of buggy code.

## 16. CI Task Graph: Separating Analysis and Policy

~~~mermaid
flowchart TD
    S["Java source / bytecode / dependencies"] --> A["Static analysis task"]
    C["Analysis cache"] <--> A
    A --> R["Raw structured findings"]
    R --> N["Normalize with provenance"]
    N --> P["Match baseline"]
    B["Versioned baseline"] --> P
    P --> G["Quality gate"]
    X["Suppression and policy config"] --> G
    G --> O["PASS / FAIL / INCOMPLETE"]
    R --> H["Human-readable report artifact"]
~~~

Separate:

1. **Analysis:** compute/reuse valid facts and findings.
2. **Report normalization:** preserve tool identity, rule IDs, locations, and versions.
3. **Baseline comparison:** existing/new/missing identities.
4. **Policy:** severity thresholds, approved exceptions, and completeness requirements.
5. **Publishing:** raw reports and reviewer views.

If `analyze` is cached, CI must still **restore the report**. If `evaluatePolicy` is cached, its key **must** include baseline/policy and every input influencing decisions. A cache hit never implies PASS by itself.

## 17. Gradle/Maven and Task-Level Caching

### 17.1. Gradle Build Cache Differs from Analyzer Memoization

A Gradle task can reuse outputs from the build cache if the plugin/task tracks inputs/outputs and cacheability properly. This differs from an analysis engine caching **method summaries** internally.

Conceptual pipeline:

~~~text
compileJava
    -> bytecodeAnalysis
        -> structured-report.xml
            -> evaluatePolicy
~~~

- Caching `compileJava` restores matching `.class` files.
- Caching `bytecodeAnalysis` restores finding reports for matching inputs.
- `evaluatePolicy` must re-evaluate against the baseline if the baseline changes, even when the analyzer report came from cache.

Do not assume every analyzer task is cacheable or every plugin's cache key covers all custom configs. Check **task inputs/outputs, plugin version, and build-cache semantics**.

### 17.2. Maven and Distinct Cache Layers

In Maven and CI, several layers can coexist:

- **Dependency cache:** avoids re-downloading JARs.
- **Compiler/incremental outputs:** avoids recompiling when inputs match.
- **Analyzer cache:** avoids recomputing CFGs/facts/findings.
- **Finding baseline:** identifies pre-existing issues.
- **Risk acceptance records:** governs authorized exceptions.

A fast build because dependencies were already downloaded **does not mean** static analysis was optimized or a baseline is active.

### 17.3. An Existing Old Report Does Not Prove Valid Task Caching

If `build/reports/spotbugs/main.xml` remains on disk from a prior run while the bytecode task was skipped due to compilation failure, CI must not treat that file as **fresh results**. Valid reuse demands provenance and matching inputs; file existence alone is no proof.

## 18. Security, Trust, and Cross-Branch Caching

Local caches, remote build caches, and object stores can speed up CI, yet require checking:

| Property | Question to answer |
|---|---|
| **Provenance** | Which inputs, tool version, and commit produced this entry? |
| **Integrity** | Does the entry have checksums/validation to detect corruption or tampering? |
| **Isolation** | Can untrusted PRs overwrite caches used by protected branches? |
| **Confidentiality** | Does the cache contain sensitive source snippets, findings, or internal APIs? |
| **Serialization version** | Does the new engine understand old cached facts? |
| **Lifetime/eviction** | Does a cache miss trigger recomputation or an empty result? |
| **Partial execution** | Could timed-out results be stored as COMPLETE? |
| **Cross-platform** | Could differing JDK/OS/toolchain alter results? |
| **Output identity** | Do restored reports match current artifacts and configuration? |
| **Access control** | Who can publish/restore entries influencing gates? |

### 18.1. Cache Poisoning

If an untrusted source injects a forged cached report with `findings=[]` and CI trusts it without verifying keys/bindings/provenance, the pipeline can falsely PASS. Distinguish a **storage-level hit** from a **semantically valid, secure hit**.

### 18.2. Baselines Also Require Access Control

A developer could add a new bug to the baseline to turn `new=1` into `new=0`. That requires no cache hack—just unreviewed edit permissions on the baseline. Therefore:

- Caches need **integrity, trust, and invalidation**.
- Baselines need **version control, review, audit, and policy-update permissions**.

These are two distinct risk surfaces, even though either can make a CI dashboard look undeservedly “green.”

## 19. Calculating Performance Gains Without Trading Away Guarantees

A basic formula:

\[
HitRate=\frac{CacheHits}{CacheHits+CacheMisses}
\]

Yet **a high hit rate does not guarantee a fast or accurate pipeline**:

- If cache hits occur on cheap tasks already taking little time, overall gain is small.
- If invalidation is coarse, hit rate drops while results stay accurate.
- If cache keys omit dependencies, an artificially high hit rate can introduce errors.
- If cache restoration/deserialization is costly, it may not beat recomputation.
- If baseline matching is already cheap, caching it may not be worth the complexity.

### 19.1. Metrics to Measure

| Metric | Helps understand |
|---|---|
| Parse cache hit/miss | Did we avoid parsing cost? |
| Summary cache hit/miss | Did we reuse interprocedural facts? |
| Re-analyzed methods | Actual invalidation blast radius |
| Recomputed SCCs | Cost of recursion/fixed points |
| Cache restore time | I/O and deserialization overhead |
| Analysis CPU/wall time | Actual performance |
| Current findings | Total warnings returned |
| Baseline matched/new | Policy state |
| Tool status | Complete, partial, failed, skipped |
| Cross-run consistency | Do findings match control full scans? |

### 19.2. Distinguishing Performance Optimization from “Warning-Count Optimization”

Cutting **CPU time** from 10 minutes to 2 minutes with a valid cache is a performance optimization. Cutting **displayed findings** from 100 to 0 via baselines/suppressions neither speeds up the analyzer nor proves the code is safer.

A trustworthy dashboard displays both **performance metrics** and **code-quality/risk metrics**, rather than blending them under a vague “optimization success” number.

## 20. How to Detect Missing Cache Invalidation

A cache may look effective when reporting frequent `HIT`s, yet **reuse correctness** must be tested via controlled changes.

### 20.1. Test Callee Changes While Caller Stays Unchanged

Suppose:

~~~java
final class Provider {
    static String get() {
        return "ok";
    }
}

final class Client {
    static int length() {
        return Provider.get().length();
    }
}
~~~

Test steps:

1. Run full analysis; save findings and summaries.
2. Modify `Provider.get()` so it can return `null`, **without editing `Client`**.
3. Run incremental analysis using the old cache.
4. Run an independent full analysis on the same code/config.
5. Compare findings in `Client.length()` and nullness state.
6. If incremental misses the new possibility while full scan finds it, inspect **dependency tracking/invalidation** before blaming the nullness rule.

### 20.2. Test Library Model Changes

An old taint summary assumed `sanitize` cleaned data for SQL contexts. Later, security policy/models clarify that API **is not guaranteed safe in the new context**.

Even with unchanged Java sources, cached source-to-sink facts may become invalid. Rule/model versions must participate in cache dependencies, or the pipeline must proactively invalidate.

### 20.3. Test Stale False Positives

1. Original code has a real null dereference.
2. Scan and cache the warning.
3. Add a null guard.
4. Incremental scan still emits the old warning.
5. Fresh full scan emits nothing.

This is likely a false positive from **stale results**, distinct from a path-insensitive CFG join false positive. The fix lies in **cache invalidation**, not suppressing the warning or increasing path sensitivity.

## 21. Baseline Matching Must Work Independently of Caching

A key test is **modifying the baseline without changing source code**.

Suppose current findings are:

~~~text
A: NULL_DEREF at Service.process
B: RESOURCE_LEAK at Loader.read
~~~

Baseline v1:

~~~text
A
~~~

Outcome:

~~~text
Current total: 2
Baseline matched: 1
New: 1
~~~

Baseline v2 adds `B`:

~~~text
A
B
~~~

New outcome:

~~~text
Current total: 2
Baseline matched: 2
New: 0
~~~

What must hold:

- If raw analysis cache is still valid, **the analyzer need not recompute**.
- **Gate matching must re-run** because the baseline changed.
- The report still includes **both A and B**.
- CI must govern **who can modify the baseline**, especially when B is a real new bug.
- Never call `new=0` “resource leak fixed.”

### 21.1. A Baseline Is Not a Store for All Cache Outputs

Some tools store baselines in XML/JSON/SARIF-like formats resembling finding reports. Because both are files, people easily mistake “the baseline is the cache.”

Distinguish by behavior:

- Delete the cache, and the analyzer **must be able to recompute** the same findings from inputs.
- Delete the baseline, and the analyzer can still **run and detect bugs**; only new/existing policy classification changes or lacks a comparison point.
- Edit source, and the cache may become invalid.
- Edit baseline, and code and facts do not change.

A file named `baseline.xml` does not define its own semantics; check whether the tool uses it as a **finding reference**, **suppressions**, or **cache database**. Filenames hint; **usage contracts decide**.

## 22. Control Full Scans and Reproducibility

Incremental optimizations need a periodic or event-driven check against **full reanalysis without computation caches** on identical inputs.

### 22.1. Verification Procedure

~~~text
Input:
    same source commit
    same dependency resolution
    same JDK and toolchain
    same ruleset and library models
    same analysis scope
    same configured budgets

Run A:
    incremental analysis with cache

Run B:
    full analysis with computation cache disabled/invalidated

Compare:
    normalized raw findings
    analysis completion statuses
    evidence paths and severity
    affected method summaries if exposed
~~~

If a tool uses nondeterministic scheduling or heuristic/resource budgets, outputs may vary in semantically neutral fields. Distinguish **formatting/ordering differences** from **bug-detection differences**; do not compare report text byte-for-byte and immediately declare incremental broken.

### 22.2. When Should Full Scans Run?

Useful checkpoints:

- Before major releases;
- After upgrading analyzers/toolchains/JDK;
- After major changes in dependencies, generated code, or module graphs;
- After editing abstract-domain settings, taint models, or source/sink contracts;
- When cache hit rates look anomalous;
- When missing warnings or stale reports are suspected;
- Periodically per policy and compute budget.

Not every PR needs a full scan if incremental mode has strong guarantees and sound operations. Yet never **claim cache soundness** solely because speed looks good.

## 23. Types of False Positives and False Negatives to Classify

| Symptom | Proximate cause | Investigation direction |
|---|---|---|
| Warning persists after bug fix | Stale cached result/report | Keys, task outputs, commit/artifacts |
| New bug missed after callee change | Missing interprocedural invalidation | Dependency graph, summaries, classpath |
| Bug missed because rule disabled | Ruleset changed | Rule configuration, exclusions |
| 0 new due to expanded baseline | Policy matching | Audit baseline edits, approvals |
| New warning mis-matched to old finding | Overly coarse fingerprint | Rule, symbol, path, context |
| Old warning treated as new | Line/refactor-sensitive fingerprint | Matching/version migration |
| Spurious taint trace via alias | Overly coarse heap abstraction | Points-to and context sensitivity |
| Spurious trace from join | Lost branch correlation | Path sensitivity, SMT/relational domain |
| JDBC sink unrecognized | Missing source/sink summary | Library model, scope |
| Tool returns no report on timeout | Incomplete analysis | Execution status, gate behavior |
| Cache from untrusted branch | Poisoned/wrong entry | Integrity, provenance, isolation |
| Baseline contains real security bug | Unaddressed technical debt | Remediation/risk policy; don't pretend FP |

**A scanner false-positive notice alone is insufficient to establish root cause.** First verify artifact/source versions and cache validity; only then evaluate CFG/abstract-interpretation semantics and trace feasibility.

### 23.1. Three Very Different Meanings of Zero Warnings

~~~text
A. Analyzer completed, no findings in current scope.
B. Analyzer returned findings, baseline matched all, 0 NEW.
C. Analyzer did not run and pipeline displayed 0.
~~~

- **A** is a negative result within scope/ruleset, not a universal proof.
- **B** is a backlog classification outcome; all current findings must still be published.
- **C** is a reporting failure or incomplete state; never treat as a clean scan.

Valid caches can skip re-running the engine while still yielding **A or B** from restored findings. Always require **cache validity and scan completeness metadata**.

## 24. Transparent CI Report Template

~~~yaml
analysis:
  commit: "<actual-commit>"
  tool:
    name: "ExampleStaticAnalyzer"
    version: "<actual-tool-version>"
    ruleset_digest: "<actual-digest>"
  inputs:
    jdk: "<actual-jdk>"
    source_or_artifact_digest: "<actual-digest>"
    dependency_lock_digest: "<actual-digest>"
    modules_scanned:
      - web
      - service
      - persistence
    excluded_modules: []
  execution:
    status: "COMPLETE"
    computation_cache:
      enabled: true
      cache_key_version: "example-k2"
      valid_hits: 140
      misses: 8
      invalid_entries: 0
      restored_findings: 12
  findings:
    current_total: 15
    baseline_reference: "<baseline-version>"
    existing: 12
    new: 3
    suppressed: "<verified-count>"
  quality_gate:
    status: "FAIL"
    reason: "New finding exceeds policy"
  proof_of_total_safety: false
~~~

**This schema and its numbers are illustrative**, not an official report of a specific tool. In particular:

- `valid_hits` must count **verified hits** per engine definition, not merely cache lookups finding an object.
- `restored_findings` is the number of restored warnings; not directly tied to baseline existing count.
- `current_total` is the total after schema-defined filters; document counting rules clearly.
- `suppressed` is populated only if the tool reports that data.
- `COMPLETE` must never be written when the scanner timed out or left required scope unscanned.
- `proof_of_total_safety: false` reminds readers that passing the gate does not prove absolute safety.

### 24.1. Keep Performance Metrics and Policy Metrics Separate

A good report displays two distinct groups:

**Analysis performance:** hits/misses, invalidated units, re-analyzed methods, wall time, memory, and cache restore cost.

**Quality/risk:** current findings, new/existing, suppressed, accepted risks, expired approvals, scan completeness, and quality gate.

Never conflate “95% cache hit rate” with “95% of warnings handled.” They measure two separate quantities.

## 25. Design and Troubleshooting Checklist

When a Java CI job uses incremental static analysis alongside a baseline, check:

1. **Engine inputs:** which sources, `.class`/JARs, classpaths, source sets, and generated code?
2. **Cache scope:** AST, CFG/IR, summaries, call graph, findings, or full task?
3. **Key completeness:** are source bytes, dependencies, JDK, tool/ruleset, library models, and sensitivity settings included?
4. **Invalidation:** do callee edits propagate to affected callers?
5. **Fixed points:** are loops/recursive SCCs recomputed accurately?
6. **Partial caches:** could timeouts/corruption be mistaken for COMPLETE entries?
7. **Cross-branch security:** do cache entries enforce provenance/integrity and proper write permissions?
8. **Output restoration:** do cache HITs restore complete findings/reports?
9. **Cache metrics:** are hits/misses and real times measured rather than just logging “up-to-date”?
10. **Baseline reference:** which branch/release baseline is used?
11. **Fingerprints:** does matching include rule/tool namespaces and review on renames/refactors?
12. **New findings:** can new findings be auto-baselined or suppressed unchecked?
13. **Gate dependencies:** do baseline/policy edits trigger re-evaluation?
14. **Suppressions:** do they hide real findings without justification?
15. **Risk acceptance:** do approvals have real authority, scope, owners, and expiry where needed?
16. **Completeness:** did the scan truly finish across required modules and rulesets?
17. **Full-scan comparison:** are controls run on engine upgrades or suspected false negatives?
18. **Report wording:** does it distinguish “0 new,” “0 total,” “cached,” “not run,” and “SAFE for P”?

## 26. Practice Exercises

### Exercise 1 — Cache HIT and Warnings

A scanner analyzed a project and found 7 warnings. The next day, with zero changes to any input affecting results, the scanner restores a valid cache.

**Question:** How many warnings should the results contain? Can it report “no warnings found because cache hit”?

### Exercise 2 — Baseline Match

Current findings are A, B, and C. The baseline contains only A and B.

**Question:** How many are existing and new? Does a cache MISS vs. HIT change the `new` count if current results are identical?

### Exercise 3 — Callee Changed, Caller Unchanged

~~~java
static String fetch() { return "ok"; }
static int use() { return fetch().length(); }
~~~

After `fetch` gains a path returning null, `use`'s code stays identical.

**Question:** Why can a cache keyed solely on `use`'s source cause a false negative?

### Exercise 4 — Cache Key Missing Ruleset

A team enables a new `RESOURCE_LEAK` rule without editing source code. The finding-result cache is keyed solely by file content.

**Question:** What is the consequence and fix?

### Exercise 5 — Baseline Update

A PR introduces a new bug B. CI flags B as NEW. The author adds B's fingerprint to the baseline without changing code.

**Question:** Does finding B disappear from analysis? How can the `new` count change? Is this a fix?

### Exercise 6 — Refactor Shifting Lines

An old warning at line 15 shifts to line 30 because comments were added. The source parse cache MISSES, yet the finding is the exact same bug.

**Question:** What will a `file+line`-only fingerprint do? Does the cache MISS mean a new bug was introduced?

### Exercise 7 — Resource Fixed Yet Warning Persists

A developer adds `try-with-resources`, yet the bytecode scanner still reports a leak. The report carries an old build ID.

**Question:** What should be checked before calling this a rule false positive?

### Exercise 8 — JDK Upgrade

Source code is unchanged, yet JDK is upgraded. Cache keys hash only `.java` files.

**Question:** Can all summary/bytecode results be reused? Which factors can change?

### Exercise 9 — Changing Baseline Without Changing Analyzer Inputs

Raw findings are already validly cached. The baseline is updated with proper review.

**Question:** Must the CFG/taint solver re-run? Which components must be recomputed?

### Exercise 10 — Corrupted Cache

CI restores a cache object failing its checksum, then returns an empty findings array and PASS.

**Question:** What went wrong? How should it be handled?

### Exercise 11 — Loops and Fixed Points

Data-flow analysis computes reaching definitions on a cyclic CFG. One transfer function inside the loop changes.

**Question:** Can we update only that node's facts and keep all successors' cached states untouched?

### Exercise 12 — Library Taint Model Changed

An API previously considered an SQL sanitizer is later determined not to guarantee safety in that context.

**Question:** Must cached taint summaries be invalidated even though source code did not change?

### Exercise 13 — Data from Another Branch

A protected branch pulls cache entries from an untrusted PR that had write access to the protected namespace.

**Question:** What is the risk and what controls are required?

### Exercise 14 — Conflated Statistics

A dashboard reads “97% optimization” when actually 97% of findings were baselined while the cache hit rate was only 30%.

**Question:** Why is the message misleading? Which two labels should be used?

### Exercise 15 — Control Full Scan

After a dependency change, an incremental scanner emits no SQL injection, whereas a full scanner with identical config finds a source-to-sink trace.

**Question:** Which causes should be investigated first? Should the rule be disabled to make reports consistent?

### Exercise 16 — Tool Did Not Run

CI skips the scanner because `.class` files are missing, yet the policy report states `0 new findings, PASS`.

**Question:** Is this a cache HIT, clean baseline, or incomplete scan? What is the right status?

### Exercise 17 — Overly Broad Invalidation

Whenever a comment is edited in one module, the engine reanalyzes the entire repository even though code semantics did not change.

**Question:** Does this corrupt results? Where is the optimization issue, and what must any refinement preserve?

### Exercise 18 — Reading the Java Demo

In `CacheVsBaselineDemo`, why does `v2-baseline-changed` report cache HIT while `new` drops from 1 to 0? Why does `v2-rules-changed` report cache MISS?

### Exercise 19 — Expired Risk Acceptance

A real SQL injection is in the baseline and had temporary risk acceptance following proper process. Approval expired, yet the analyzer cache still hits.

**Question:** Does the cache HIT allow the quality gate to keep passing? What must change?

### Exercise 20 — Designing a Test Suite

Propose at least **six** regression cases to verify computation caching, baseline matching, and quality gating on a multi-module Java project.

## 27. Suggested Solutions

**Exercise 1.** All 7 warnings remain in the restored results. A cache HIT skips recomputation, never drops findings. Record cache status and completeness separately.

**Exercise 2.** Existing (A/B) = 2, new (C) = 1. If current findings and baseline are identical, cache HIT vs. MISS does not alter comparison results.

**Exercise 3.** The callee's return summary changed while caller source did not. Keying solely on caller source reuses the stale non-null conclusion and misses a real dereference. Dependency invalidation is required.

**Exercise 4.** Old results lacked the resource rule and can miss real findings. Result-cache keys must include ruleset/tool versions or invalidate when rulesets change.

**Exercise 5.** B remains in current findings. The `new` count drops from 1 to 0 due to matching, yet code and risk stayed identical. This is not a fix and requires policy review.

**Exercise 6.** A `file+line` fingerprint can misclassify the old bug as new; there is no causal link saying a cache MISS created a new bug. Match by code context/symbol/rule with review.

**Exercise 7.** Check compiled JARs, commit, tool task wiring, cache keys, and report provenance. The scanner may have analyzed old bytecode rather than hitting a data-flow FP.

**Exercise 8.** Not by default. Compiler APIs, bytecode targets, annotation processing, library semantics, and tool compatibility can all change. Keys/invalidation must cover influential factors.

**Exercise 9.** No need to recompute analysis if raw facts/findings are valid and policy is decoupled. Recompute baseline matching, suppressions, and gate under the new inputs.

**Exercise 10.** Invalid cache objects must be rejected and trigger reanalysis or FAIL/BLOCKED per policy—never empty findings. Enforce integrity validation and auditing.

**Exercise 11.** No. Successors depend on transfer outputs, and loops require fixed-point convergence. Use a worklist and propagate to affected nodes.

**Exercise 12.** Yes. Taint models affect summary semantics; caches must track model versions/digests and recompute affected facts.

**Exercise 13.** Cache poisoning can inject fake results or hide findings. Enforce isolation, write permissions, provenance, content/key integrity, and namespace policies.

**Exercise 14.** Baseline-match rate measures the share of known issues over time; cache hit rate measures computation reuse. Report `cache_hit_rate=30%` and `baseline_matched_rate=97%` explicitly with denominators.

**Exercise 15.** Check dependency invalidation, callee summaries, call graph, classpath/library models, exact input artifacts, and scope; run an aligned control comparison. Never disable rules to hide discrepancies.

**Exercise 16.** Incomplete/blocked scan due to missing inputs, neither a valid hit nor a clean baseline. Record `BYTECODE_SCAN_NOT_RUN` and handle gating per policy.

**Exercise 17.** Results stay sound yet time is wasted. Refine dependency graphs, semantic hashing, or summary equivalence only when proven not to skip semantically relevant changes.

**Exercise 18.** Adding the second finding to the baseline shifts its classification NEW→EXISTING while raw source/rules stayed identical (cache HIT). Changing the ruleset altered the cache key, causing a MISS and reanalysis.

**Exercise 19.** No. A cache HIT certifies valid computation reuse, not an extension of an expired approval. The gate must read current risk-acceptance status and reapply policy.

**Exercise 20.** Examples: (1) re-run unchanged inputs → cache HIT, findings preserved; (2) add new bug → invalidate, NEW; (3) fix old bug → recompute, finding gone after verification; (4) callee changes, caller unchanged → warning updates; (5) ruleset/JDK/library model changes → proper invalidation; (6) baseline changes → re-match while reusing raw findings; (7) corrupted cache → reject, never PASS empty; (8) scanner timeout → UNKNOWN; (9) shifted lines → identity matching with review; (10) full scan control vs. incremental.

## 28. Summary

- **Computation caches** reuse ASTs, CFGs, data flow, summaries, or findings when all relevant dependencies stay unchanged.
- **Finding baselines** distinguish **existing** from **new** to manage backlog; they do not directly speed up the scanner and never fix bugs.
- **Cache keys** express validity conditions for a computation; **finding fingerprints** express the identity of a warning across scans. Never use them interchangeably.
- **A valid cache HIT still returns complete findings**; **a valid baseline MATCH changes only classification/gating**, never making a finding safe.
- **Incremental analysis** must track sources, dependencies, library models, compiler/JDK, rule configs, call graphs, and summary dependencies. Callee changes can force reanalyzing callers with unchanged source.
- **Fixed points and recursive SCCs** may need recomputation to reflect both additions and retractions of abstract states.
- **Stale caches** can cause false positives or false negatives; **faulty baseline matching** can make CI mistake new bugs for old ones.
- **Suppressions and risk acceptance** are separate governance mechanisms that cannot be inferred from caches/baselines.
- **Proving cache correctness** requires cache keys/provenance, invalidation, integrity, and control comparisons against full scans when appropriate.
- In **IDE, Gradle/Maven, and CI**, publish two separate metric groups—analyzer performance and finding/policy status—while distinguishing COMPLETE, HIT, MISS, SKIPPED, and UNKNOWN scans.

**Key Question:** “Were these analysis results reused because **inputs and dependencies remained equivalent**, or was this finding skipped at the gate because **it was already in the backlog**? Those two reasons must never be conflated when evaluating Java code safety.”
