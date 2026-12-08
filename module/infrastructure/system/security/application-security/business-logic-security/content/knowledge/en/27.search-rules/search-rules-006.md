# Search timing leakage: leaking information through search timing

## 1. Withholding documents can still disclose their existence

A user is permitted to view only records from their own department. When searching for a confidential keyword belonging to another department, the API always returns an empty list. Yet the request runs noticeably slower because the backend searches the entire tenant, fetches candidates, and invokes authorization checks for each hidden document.

If that difference is stable and observable, the caller can infer that matching documents exist despite receiving no IDs, titles, or contents.

**Search timing leakage** is the inference of out-of-scope information from timing or other observable performance characteristics of the search process.

This is a side channel: the data need not appear in the response body, yet it alters the work performed by the server and leaves traces in the response.

Not every slow query is a vulnerability, and not every timing gap is proof of an attack. You must establish that the observation distinguishes a secret condition the caller is not permitted to know.

In business logic security, this matters whenever the system must conceal the existence of records, customers, transactions, projects, or data across tenants or organizational units.

## 2. Define the secret and observation model

### 2.1. State clearly what the caller must not learn

Questions to clarify:

- Does a given record exist?
- Is there any document containing a sensitive keyword or attribute?
- Does a customer/transaction belong to a restricted group?
- Did a recent change in a private dataset affect a cache or index?

If the caller is permitted to know a fact, timing dependence on that fact is not by itself unauthorized leakage. Security scope must be defined prior to evaluation.

### 2.2. Hold permitted data constant when comparing

A useful reasoning method compares two system states:

```text
Identical:
    actor, tenant, read permissions, query, and data the actor is allowed to know.

Different:
    one secret fact or out-of-scope document.

Question:
    do external observations distinguish those two states?
```

Comparing a common word against a random string and seeing different query latencies does not prove a leak. Two terms naturally have different search characteristics for ordinary reasons.

Comparisons must eliminate public causes rather than simply picking two requests with different latencies.

### 2.3. Observations extend beyond total wall-clock time

| Observation channel | Example |
|---|---|
| End-to-end timing | Time to first byte, full response completion, or timeout |
| Diagnostic headers | DB/index timing, cache hit/miss, processing step counts |
| Response shape | Status, length, error type, cursor, or `hasNext` flag |
| Derived data | Counts, facets, scores, snippets, or suggestions |

If a count already exposes the number of hidden documents, that is a direct leak to fix rather than focusing solely on adding timing noise. Evaluate the full set of observations, not just an emptied body.

## 3. Mechanisms that commonly cause timing leakage

### 3.1. Searching broadly and then checking permissions per candidate

```text
search over a broad set
→ receive N candidates
→ invoke permission check or load ACL for each candidate
→ discard all unauthorized items
→ return []
```

If `N` depends on the number of matching secret documents, latency becomes an indicator of them. Stripping all hits prior to serialization does not erase the work already spent.

Loops loading owners, groups, grants, or full records individually widen the gap further, especially when calling external services.

### 3.2. Existence and non-existence branches do different work

Example exact-ID lookup:

```text
does not exist → return immediately
exists but unauthorized → load owner, relationships, and policy, then return the same 404
```

The response bodies look identical, yet execution paths differ. Scoped queries and uniform handling can shrink the gap, though a single query does not automatically guarantee data-independent timing.

### 3.3. Aggregations, highlights, or snippets still run on hidden documents

An engine may compute facets, score explanations, or retrieve full text before the application filters items. Even if those parts are withheld, their processing still affects timing.

Never compute sensitive data needlessly and hope omitting it from the response closes every side channel.

### 3.4. Shared caches and indexes

A cache hit can be faster than a miss; an index may traverse different posting lists or candidates depending on data. If that state correlates with a secret, a signal can emerge.

However, observing faster/slower cache timing directly indicates only a cache-path difference under certain assumptions. Never jump straight to claiming it proves a specific secret document exists; trace the inference chain and alternative causes.

### 3.5. Correct logical filtering does not prove cost independence

Tenant/ACL predicates may yield exact functional results while query plans, index statistics, or shared resources still vary work with out-of-scope data.

Therefore, seeing `tenant_id` in SQL or a filter in an engine request does not prove immunity to timing leakage. Inspect actual execution and external observability under the threat model.

## 4. Start with authorization and field-level search permissions

### 4.1. Scope is server-determined data

Actor, tenant, owner/department boundaries, and grants must come from authoritative sources. User filters only narrow that scope—never replace it or introduce `OR` branches escaping it.

If mandatory scope cannot be evaluated, never fall back to searching everything and filtering afterward. A policy failure must not widen data or make work depend on a secret set.

### 4.2. Never allow searching on attributes policy forbids inferring

Hiding a field from responses while allowing filters over arbitrary values creates an attribute oracle. Timing is only one of several observable signals callers can exploit.

Evaluate field permissions across searching, filtering, sorting, faceting, and highlighting. Permission to view a title does not grant permission to probe salaries, payee accounts, or internal investigation labels.

### 4.3. Concealing existence requires a consistent response contract

When policy forbids unauthorized users from learning whether a document exists, choose consistent not-found/unauthorized handling such as a generic `404` within that scope.

Never return the same status alongside an owner name, distinct error subtype, or header confirming a hidden record exists. At the same time, identical status codes and bodies do not prove timing is safe.

### 4.4. Do not turn detectors into new oracles

Never return "your query matched 12 private documents" or demand step-up authentication only when secret hits match, if that fact itself must remain confidential.

Rate limits, challenges, and error messages are also observations. Reactions triggered by secret data must be evaluated as part of the contract rather than treated as purely automatic defenses.

## 5. Reduce work dependent on unauthorized data

### 5.1. Plan queries within scope from the start

Prefer pushing mandatory scope onto the query/candidate set actually processed by the engine as supported, rather than fetching all hits and calling ACL checks `N` times.

Precompute actor scope, model relationships appropriately, and batch necessary checks. Avoid branches like `existsAnywhere` prior to checking scoped access.

This eliminates a major signal source, though it does not guarantee constant-time execution for all scoped queries.

### 5.2. Java illustration of flow structure

Dependencies represent illustrative application contracts, not built-in engine APIs.

```java
SearchResult search(UUID tenantId, SearchInput input) {
    ActorContext actor = identity.requireTenantActor(tenantId);
    SearchCriteria criteria = queryRules.validateAndBound(input);

    ReadScope scope = readScopes.requireCurrentScope(actor);
    fieldPolicy.requireAllowedSearchOperations(actor, criteria);

    ScopedSearchPlan plan = plans.build(
            scope, criteria, queryBudgets.forActor(actor));

    ScopedSearchData data = searchRepository.execute(plan);

    return presenter.toPermittedResponse(
            actor, data, criteria.requestedPublicMetadata());
}
```

Contracts that must be genuinely implemented:

- `scope` cannot be overridden by client queries.
- The repository never drops scope in exact-ID, count, facet, or fallback paths.
- Unneeded or unauthorized fields/metadata are neither fetched nor computed unboundedly.
- Query budgets prevent unbounded recheck loops scanning secret candidates.
- The presenter never returns raw timings, candidate counts, or sensitive debug data.

This code is not a constant-time implementation. Execution plans, caching, indexing, and authoritative source usage still require dedicated evaluation.

### 5.3. Consider partitioning along security boundaries

Separate indexes or namespaces per tenant can reduce cross-tenant work and unintended data dependencies. Even so, private documents within the same tenant can still create leakage channels.

Do not assume every user needs a dedicated index; that carries heavy operational cost and complexity. Choose partitioning suited to the isolation level actually required and verify it on that architecture.

### 5.4. Inspect the data layer and real execution paths

Examine query plans, candidate scans, ACL load counts, dependency requests, and snippet/aggregate generation in observable environments.

Internal metrics help diagnose root causes. They should not be exposed to arbitrary callers merely for debugging convenience.

## 6. Metadata, caches, and stale indexes must be handled together

### 6.1. Metadata can sharpen timing signals

Headers like `Server-Timing` or cache/engine metadata can help callers strip out network jitter and isolate server cost. Fields such as index lookup time, shard count, or candidate count should be evaluated before public disclosure.

Removing diagnostic headers does not eliminate external timing observation, but avoids handing callers extra precision needlessly.

### 6.2. Emptied counts/facets can still perform secret work

If an API omits counts yet the engine still computes corpus-wide counts, the latency of that step persists. Eliminate unnecessary work or execute it within proper scope rather than merely stripping the response field.

Autocomplete and spelling correction also need permitted sources. An intentionally curated public dictionary differs fundamentally from suggestions built over private titles and filtered at the end.

### 6.3. Index ACLs are a potentially lagging replica

After grant revocation or ownership transfer, an index may still hold stale candidates. A final recheck can block returning hits, yet the number of rechecks and precomputed metadata still depend on that stale data.

Enforce suitable freshness: index synchronization, scope-level version/watermark checks, alternate sources, or failing closed when insufficient evidence exists. Asynchronous invalidation events do not automatically achieve instant revocation.

Never claim all observation channels from stale ACLs vanished merely because hits were stripped from the body.

### 6.4. Caches must be partitioned by permissions and data

A response cache keyed solely by keyword can directly leak unauthorized data. First and foremost, partition by tenant, actor/field permissions, filters, and relevant versions per contract.

Then evaluate whether hit/miss timing on a shared cache discloses a state policy aims to conceal. Plan caches and result caches serve different purposes; do not lump every cache timing gap into the same bug class.

## 7. Why random sleeps are not a complete fix

### 7.1. Added noise can be averaged out across observations

If the path with secret documents consistently performs more work, adding random delay does not eliminate that underlying correlation. Callers can aggregate multiple samples as long as their query budget permits.

Noise also slows legitimate users and holds resources longer. Never use it instead of fixing scope, existence branches, or metadata.

### 7.2. Minimum-latency floors do not mask every branch

A latency floor only delays fast requests up to a common mark. Branches slower than the floor, timeouts, or queueing effects can still diverge.

If padding is used as a supplementary layer, understand processing bounds, overrun behavior, concurrency impact, and remaining observables. Do not pick a millisecond number and label the system "constant-time" in docs.

### 7.3. Busy waits create unnecessary defensive overhead

CPU-burning wait loops worsen overload conditions. Asynchronous delays also retain other resources depending on design, so they are not zero-cost.

Evaluate padding within system budgets and the threat model only if genuinely needed. Eliminating secret work and reducing output exposure remain the foundation.

### 7.4. Constant-time comparison solves only matching equality checks

A secret comparison may need an appropriate implementation, yet swapping string comparison functions does not make an entire search spanning databases, indexes, ACLs, and networks constant-time.

Never cite a safely named helper function to extrapolate guarantees to the whole request. Guarantees must match the exact scope analyzed and tested.

## 8. Query budgets and resource isolation

### 8.1. Slowing sample collection does not replace fixing the oracle

Rate limits, concurrency caps, and query budgets curb abuse and sample volume while protecting availability.

However, a strong oracle can disclose information in very few requests. Never claim rate limiting alone eliminates timing leakage.

### 8.2. Bound cost via query structure

Cap query length, clause counts, ranges, wildcards/prefixes, page sizes, expansions, and requested metadata per contract.

Budgets based on public query structure prevent overly expensive requests without reacting to the count of matching secret documents. Even so, actual execution cost must still be monitored and bounded at the source.

### 8.3. Actors/tenants and shared resources

Multiple users can share one IP, and one principal can use multiple addresses. Align quotas with authenticated actor/tenant and operation class rather than a single network signal.

Shared queues, connection pools, caches, and workers can introduce cross-task dependencies. If security requirements demand strong isolation across those dependencies, evaluate resource architecture rather than editing query text alone.

### 8.4. Errors and overload must not widen scope

Never disable ACLs or switch to global search when the scope service slows down. When mandatory conditions cannot be established, stop under a fail-safe contract.

Error responses must also never indicate a request timed out because private hits matched. Sensitive diagnostics belong on internal channels with appropriate access controls.

## 9. Controlled empirical evaluation

### 9.1. Design two test worlds

Prepare two states where the actor sees the exact same authorized data and sends the exact same query:

- One state without the target secret fact.
- One state with that fact present, while the actor remains unauthorized to know it.

Ensure the index reflects the intended test state for the scenario. If the index has not updated yet, both executions may look identical and yield a false-negative conclusion.

Never compare two environments with entirely different hardware, topologies, or permissions and attribute every difference to the secret fact.

### 9.2. Control noise sources

Account for connections/TLS, request sizes, auth paths, concurrent load, warm/cold caches, public dataset size, and dependency states.

Alternate or interleave trial order in a controlled manner instead of running all group A then all group B while background load shifts. Separate cache regimes if they answer different questions.

Do not flatten everything to the point of disabling the exact cache/index mechanisms under evaluation. Document assumptions and control variables explicitly rather than applying one rigid measurement formula.

### 9.3. Java harness illustration in a test environment

These helpers represent illustrative contracts. This snippet does not test a live system inside this lesson.

```java
List<TimingObservation> observations = new ArrayList<>();

for (TrialCase trial : trialPlan.randomizedCases()) {
    fixtures.prepareComparableWorld(trial);
    fixtures.awaitRequiredIndexState(trial);
    cacheRegime.prepareAccordingToPlan(trial);

    long started = System.nanoTime();
    SearchResponse response = testClient.searchAs(
            restrictedActor, fixedSearchRequest);
    long elapsed = System.nanoTime() - started;

    observations.add(new TimingObservation(
            trial.label(),
            elapsed,
            response.normalizedPublicObservation()));
}
```

Setup steps sit outside the timed window, yet can still affect subsequent cache state and load. The harness must implement the intended control plan rather than merely calling a helper named `comparable`.

Measure at a test client reflecting that harness's observation path. A microbenchmark calling a repository directly does not automatically represent a user's network-level observability.

### 9.4. Analyze distributions, not just a single fast/slow sample

Examine distributions, overlap, effect sizes, and stability under realistic conditions. An isolated median or tail latency does not prove a secret is reliably inferable.

A statistically significant difference may not be practically exploitable within an actor's query budget. Conversely, noise in one test environment does not prove all environments are safe.

If using a classifier to test distinguishability, evaluate on held-out data while controlling confounders. Never report accuracy solely on the same samples used to tune thresholds.

### 9.5. Draw conclusions proportional to evidence

A sound conclusion states the secret, actor permissions, measurement conditions, observation mechanism, observed distinguishability, and remaining caveats.

Never declare "zero timing leakage" just because one test fell below an arbitrary threshold. Nor conclude a secret document exists simply because a production query ran slowly without ruling out public causes.

## 10. Responses, auditing, and handling findings

### 10.1. Maintain the non-disclosure contract

Responses for unauthorized objects must match policy on existence, body, metadata, and related paths. Never expose rejected candidate counts, ACL branches, or latency reasons tied to private data.

Source timestamps and metadata also need safe semantics. Never inadvertently expose global index state or private corpus changes if that information is out of scope.

### 10.2. Sufficient internal observability for root-cause analysis

Track per-stage timings, candidate counts examined, authorization calls, cache regimes, index/ACL versions, and query plan references within necessary bounds.

Query text and document references can be sensitive. Do not store verbatim keywords, hit contents, credentials, or private responses by default. Restrict viewer access and retention for diagnostics.

### 10.3. Do not infer intent from a single expensive query

Legitimate users may search rare terms, apply supported filters, or hit slow dependencies. Timing variance alone does not prove they are probing secrets.

Aggregate repeated patterns, target counts, query types, and context per policy to detect abuse. Never let an automated reaction reveal extra information confirming that a query matched hidden data.

### 10.4. Remediate the mechanism rather than muting alerts

If the root cause is post-filtering secret candidates, fix the query plan, scope, and supporting data structures. If it is metadata, remove unnecessary disclosures. If it is lagging ACLs, address freshness and source boundaries.

After fixing, rerun functional scenarios and controlled timing evaluations. Never just raise detector thresholds or inject delays so charts look flatter.

## 11. Testing and regressions

| Scenario | What to verify |
|---|---|
| Same query, permitted data unchanged, secret document added | Observations disclose nothing directly and timing is evaluated against threat model |
| Non-existent ID vs. private ID | No unnecessary existence response or cost branch when policy conceals existence |
| Many unauthorized candidates followed by post-filtering | No unbounded secret work loop; remediation mechanism is measured |
| Count omitted yet engine still computes globally | Verify backend work, not only JSON payload |
| Snippets/facets/autocomplete on restricted corpus | No out-of-scope disclosure or unnecessary processing |
| Filtering on an uninferable field | Blocked per contract, creating no attribute oracle |
| Warm/cold caches and actor/tenant namespaces | Returns no wrong data; timing channel assessed separately |
| Permission revoked while index is stale | Leaks no hits/metadata and accounts for recheck impact |
| Timing/cache/debug headers enabled | Exposes no diagnostics exceeding policy |
| Scope source fails or query exceeds budget | Never falls back to broad search or reveals hidden hits |
| Permitted data actually changes | Query remains functionally accurate; do not conflate normal timing shifts with leaks |
| Actor permitted to search target document | Positive case still succeeds without blocking everything to equalize timing |

### 11.1. Separate functionality, content leakage, and timing leakage

First verify items, counts, facets, suggestions, and private fields are never leaked. Then evaluate timing with controlled data, actors, and queries.

Never return less data or always fail requests just to make timing tests "pass" while breaking valid API functionality.

### 11.2. Avoid brittle millisecond assertions

Tests asserting every request finishes within identical milliseconds typically measure OS scheduling and noise rather than meaningful security guarantees.

Maintain functional regression tests for mechanisms such as no global `exists`, scope placed properly in the pipeline, bounded metadata, and no uncontrolled N+1 checks. Evaluating timing distributions requires proper measurement plans and evidence-based conclusions.

### 11.3. Preserve reproducibility

Record seeds/trial ordering, cache/index configuration, data scope, code/policy versions, and key assumptions. Never put real secret data into fixtures solely to create a measurement label.

Whenever changing search engines, ACL schemas, query planners, caches, or metadata, re-evaluate paths that could make work depend on unauthorized documents even if logical policies remain unchanged.

## 12. Self-review checklist for search timing leakage

Before concluding a search endpoint preserves confidentiality, answer:

1. Which out-of-scope facts could be inferred, and what can the actor observe?
2. Was permitted data held constant during comparisons, or is normal query cost being confused with secrets?
3. Is there broad searching, per-candidate ACL checks, or `exists` branching before scope?
4. Do counts, snippets, autocomplete, or debug paths process or expose out-of-scope data?
5. Does logical scope actually reduce unauthorized work in the engine, or merely filter the final response?
6. Do stale caches/indexes and authorization sources meet required freshness?
7. Do headers and metadata make measuring secret signals easier?
8. Are rate limits/padding acting as supplementary layers or being used instead of fixing the leak mechanism?
9. Do experiments control noise, analyze distributions, and measure distinguishability outside threshold-tuning samples?
10. Do legitimate flows still work, and do conclusions accurately state the limits of the evidence?

Defending against search timing leakage requires minimizing observable dependence between secret data and response execution. Sound scope is foundational, while execution plans, caching, metadata, and measurement rigor must all be addressed; an empty response body or a random sleep never creates that guarantee by itself.
