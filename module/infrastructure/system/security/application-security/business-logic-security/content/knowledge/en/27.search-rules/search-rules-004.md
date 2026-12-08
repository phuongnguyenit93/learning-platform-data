# Search ranking manipulation

## 1. When search ordering becomes a business security issue

In the **Search Rules** chapter of Business Logic Security, search ranking manipulation refers to acting against policy on ranking data or signals to push an object higher, push others lower, or steer users into making decisions based on a distorted order.

Not every ranking shift is an attack. Users entering precise keywords, suppliers writing clearer descriptions, or genuinely popular items can legitimately change ordering. Problems arise when an actor abuses content-editing permissions, API parameters, or interaction events to exceed their designed bounds of influence.

Consider a procurement system with an approved equipment catalog. Users search for "printer," while suppliers can edit titles and descriptions for their items. If a supplier sets `verified=true` on their own, sends `boost=1000000`, or emits floods of fake clicks to claim the top spot, search results can steer wrong selections without exploiting any syntax flaw.

In this module, ranking defenses must align with other invariants: unauthorized objects still never appear; unapproved items do not become purchasable; ranking does not grant permission to alter prices or skip approvals; replayed events must not count as multiple independent pieces of evidence.

## 2. Separate eligibility to appear from ranking score

### 2.1. Two decisions with distinct roles

A search pipeline should separate:

```text
Eligible candidate set E:
  correct tenant
  AND authorized to search/read the object
  AND satisfies business conditions for the list type
  AND matches the query per search contract

Result ordering:
  rank elements of E using server-side policy
```

For example, a "purchasable catalog" contains only approved and active items accessible to the buyer. A high relevance score cannot substitute for that requirement.

| Rule | Type | Appropriate representation |
| --- | --- | --- |
| Correct tenant | Mandatory condition | Predicate restricting candidate set |
| Object read permission | Mandatory condition | Active policy/ACL |
| Approved for purchase catalog | Mandatory business condition in example | Authoritative state predicate |
| Title matches keyword | Match condition and/or contracted relevance signal | Query over permitted fields |
| Verified supplier | Product-defined signal or condition | Field managed by trusted verification flow |
| Valid engagement level | Soft signal | Verified values with bounded influence |

Never use "add bonus points if tenant matches" instead of "include only matching tenant." Likewise, never use a low score to represent an authorization denial and hope the item stays out of top results.

### 2.2. Score is not business proof

Ranking first does not mean an object is approved, its price is confirmed, or the actor has permission to perform every action on it. Subsequent ordering or approval commands must read authoritative data and re-verify tenant, action, state, version, price, and appropriate limits.

If a risk-review queue requires mandatory priority tiers, do not let order-creator editable text dictate the entire ordering. A server-determined business priority tier may need to take precedence over relevance. In that case, test that priority tier as an invariant rather than only monitoring average search quality.

## 3. Map signal sources and write permissions

Before tuning a scoring formula, identify who produces and who can modify each input:

| Input | Actors who may influence it | Risk | Required boundary |
| --- | --- | --- | --- |
| Search string | Searcher | Injecting field/boost syntax if API interprets too broadly | Clear query contract, server-side query builder |
| Title, description, tags | Content owner or supplier | Keyword stuffing, spoofing verified labels | Content limits and bounded scoring influence |
| `verified`, `approved`, `priorityClass` | Dedicated admin/business workflows | Self-promoting state via mass assignment | Per-property write authorization |
| Clicks, impressions, saves | Browser and tracking system | Replay, bots, self-interaction | Context verification, deduplication, contribution caps |
| Completed transactions | Authoritative business workflow | Using test or refunded orders as "purchase proof" | Define qualifying events and handle adjustments |
| Weights, models, sort | Managed server configuration | Client forcing a different policy or self-boosting | Versioning, change permissions, and auditing |

Naming a field `trusted` does not make its data trustworthy. You must know which write paths can update it and which sync paths feed it into the index.

Allowing users to modify sensitive properties beyond their granted scope is an object property-level authorization flaw, described in [OWASP API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

## 4. Common manipulation vectors

### 4.1. Controlling query DSL, field boosts, or sorts

An API that accepts a search request yet forwards a raw client JSON object straight to the search engine can inadvertently expose `script_score`, `function_score`, internal field names, or uncontracted sorting options.

The search engine supporting those features is not the bug. The bug is the application delegating ranking configuration authority beyond what the user is permitted to control.

An API design might accept only:

```json
{
  "text": "máy in",
  "category": "OFFICE_EQUIPMENT",
  "sort": "RELEVANCE",
  "pageSize": 20
}
```

The server maps `RELEVANCE`, `PRICE_ASC`, or supported options onto a structurally fixed query. A valid sort option changes only ordering per contract; it must never drop tenant, authorization, or status conditions.

If the product supports advanced search syntax, restrict allowed fields, operators, and costs. Never confuse SQL string escaping with controlling the semantics of another query language. Similarly, safely embedding a string inside JSON is not proof that all operators inside that string are permitted.

### 4.2. Keyword stuffing and content noise

Suppliers may repeat "genuine verified printer" across titles, descriptions, or hundreds of tags. Actual impact depends on the analyzer, fields, ranking algorithm, and configuration.

Do not assume scores always grow linearly with repetition. Lucene documents BM25's term-frequency saturation and document-length normalization in [Lucene — Similarity ranking models](https://lucene.apache.org/__root/docs.lucene.apache.org/core/9_12_0/core/org/apache/lucene/search/similarities/package-summary.html). Those properties also do not prove a system is immune to all forms of content manipulation.

Useful controls include tag counts, field lengths, duplicate-content limits, and write permissions on heavily weighted fields. The word "verified" in a description must never alter the authoritative verification field.

### 4.3. Writing features directly or syncing from the wrong source

A content-update API accepting `rankingScore`, `trustedPopularity`, or `priorityClass` in its body can let suppliers boost their own scores. A similar bug occurs in indexing pipelines when CSV imports overwrite fields managed by the verification system.

Maintain per-operation writable field allowlists and identify authoritative sources when merging data. Do not protect only the admin UI while import endpoints or background workers still accept the same fields from lower-trust sources.

### 4.4. Generating fake interaction signals

If every request to `/click` increments popularity, an actor can replay the same interaction or generate clicks across related accounts. Higher rank can then generate further organic impressions and clicks, forming a feedback loop that amplifies the initial signal.

OWASP classifies repeating clicks, requests, or submissions to skew metrics as **OAT-016 Skewing**. See [OWASP Automated Threats — Skewing](https://owasp.github.io/www-project-automated-threats-to-web-applications/assets/oats/EN/OAT-016_Skewing.html).

## 5. Construct queries with explicit mandatory conditions

### 5.1. A structure prone to scope bypass

The example below places tenant inside a scoring branch instead of a mandatory constraint:

```json
{
  "query": {
    "bool": {
      "must": { "match_all": {} },
      "should": [
        { "term": { "tenant_id": "T-A" } },
        { "match": { "title": "máy in" } }
      ]
    }
  }
}
```

In Elasticsearch, when a `bool` query contains `must` or `filter`, `should` clauses are optional by default unless configured otherwise. The structure above does not restrict documents to tenant A. This behavior is documented in [Elasticsearch — Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query).

Simply raising the boost on tenant A will not fix the authorization flaw. Other tenants' objects can still enter the matching set.

### 5.2. Separate query matches, filters, and optional signals

An illustrative server-built query for the procurement catalog:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "T-A" } },
        { "term": { "catalog_state": "ACTIVE_APPROVED" } },
        {
          "bool": {
            "should": [
              { "term": { "owner_id": "U-LAN" } },
              { "term": { "reader_ids": "U-LAN" } }
            ],
            "minimum_should_match": 1
          }
        }
      ],
      "must": [
        {
          "multi_match": {
            "query": "máy in",
            "fields": ["title^2", "public_description"]
          }
        }
      ],
      "should": [
        {
          "term": {
            "verification_status": {
              "value": "VERIFIED",
              "boost": 1.3
            }
          }
        }
      ]
    }
  }
}
```

IDs, states, and field lists in this example are generated from server-side context and policy, not copied freely from the request body. `reader_ids` illustrates ACL representation; real systems may use relations or other authorization mechanisms.

The owner-or-shared branch requires at least one matching condition. The `VERIFIED` clause adjusts relevance only among documents already satisfying all mandatory filters; it is not proof of access permission.

Index lag for ACLs and states must be managed. If the source of truth has revoked access while `reader_ids` has not yet updated, queries over the stale index can still violate policy. Depending on revocation SLAs, use synchronous updates, appropriate version/permission checks, or pre-disclosure rechecks. If candidates must be post-filtered after search, design metadata and pagination accordingly rather than pretending a single page suffices.

## 6. Bound the influence of each feature

### 6.1. Write invariants instead of only tuning weights

Examples of testable requirements:

```text
No score ever brings an unauthorized document into the response.
Supplier-edited content never changes verification status.
Replaying the same event never increments accepted interactions a second time.
Popularity contributes at most a defined fraction to the soft score.
When mandatory priority tiers exist, soft scores never override a higher tier.
Policy/model versions are chosen by the server, not declared by the client.
```

"Popularity scores are usually small" is not a guarantee. Define valid ranges and handling for malformed values: negative, out-of-bounds, non-finite, or missing authoritative source.

### 6.2. Do not misunderstand search engine limits

Elasticsearch provides `function_score`, score-combination modes, and `max_boost`. Those parameters control score calculation, not authorization. You must also understand which component `max_boost` caps before it combines with the query score. See [Elasticsearch — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query).

A `min_score` threshold does not replace status or authorization predicates. If relevance scores shift across queries or index versions, the same object can cross the threshold without any underlying business change.

Normalizing scores into a tidy numeric range also does not eliminate manipulation. PostgreSQL notes that certain rank normalization options only rescale scores without changing order, and documents how frequency, proximity, and field weights affect rank. See [PostgreSQL — Ranking Search Results](https://www.postgresql.org/docs/18/textsearch-controls.html#TEXTSEARCH-RANKING).

### 6.3. Mandatory priorities need structural boundaries

Suppose an internal queue uses a `priorityClass` assigned by a risk service. If tier 2 must always rank above tier 1, sort by a tuple:

```text
priorityClass descending
softScore descending
id ascending to break ties
```

This is a design choice for that workflow, not a requirement that every procurement catalog use priority tiers. It creates a much cleaner boundary than adding a large constant to a score and hoping nothing else overtakes it.

This guarantee governs only ordering across tiers within the matching set. It does not prove the top 20 results contain every order requiring review, or that a narrow search filter covers all compliance obligations.

## 7. Java illustration: bounded soft score and separate priority tier

This snippet illustrates a server-side reranking step after the eligible candidate set has been established. The data types are application components to implement; the example does not replace authorized queries or signal-verification pipelines.

```java
public record RankKey(UUID id, int priorityClass, double softScore) {}

public RankKey rank(
        EligibleCandidate candidate,
        TrustedRankSignals signals,
        TrustedRankingPolicy policy) {
    if (!candidate.id().equals(signals.itemId())) {
        throw new IllegalArgumentException("Signal belongs to another item");
    }

    double rawTextScore = candidate.textScore();
    if (!Double.isFinite(rawTextScore) || rawTextScore < 0) {
        throw new InvalidRankingFeatureException();
    }
    if (signals.acceptedInteractions() < 0 || policy.interactionCap() <= 0) {
        throw new InvalidRankingFeatureException();
    }

    double text = rawTextScore / (1.0 + rawTextScore);
    double popularity = Math.min(
        signals.acceptedInteractions(), policy.interactionCap()
    ) / (double) policy.interactionCap();
    double verified = signals.verified() ? 1.0 : 0.0;

    double soft = 0.70 * text + 0.20 * popularity + 0.10 * verified;
    return new RankKey(candidate.id(), signals.priorityClass(), soft);
}

public static final Comparator<RankKey> RANK_ORDER =
    Comparator.comparingInt(RankKey::priorityClass).reversed()
        .thenComparing(
            Comparator.comparingDouble(RankKey::softScore).reversed())
        .thenComparing(RankKey::id);
```

Coefficients and caps illustrate bounded influence, not an optimal relevance formula. The text-score transform is monotonic for valid inputs and yields a bounded component; it does not turn a score into a probability that a document is correct or safe.

Conditions for use:

- `EligibleCandidate` must only be instantiated inside a pipeline that already verified candidate eligibility; never deserialize it directly from a request and treat it as authorized.
- `TrustedRankSignals` must originate from a protected store/pipeline. A Java class named `Trusted` does not validate data on the system's behalf.
- `verified` and `priorityClass` must not come from supplier descriptions, tags, or content-update DTOs.
- `interactionCap` and policy version are managed by the server. When weights change, record the version and update the corresponding test oracle.
- Malformed feature data needs a clear policy: reject, quarantine the feature, or apply an approved fallback. Never fall back by dropping authorization conditions.
- When reranking only a top-N set selected by an earlier stage, ensure reranking operates strictly within that set. Documents excluded prior to reranking must not be resurrected by downstream algorithms.

With machine-learned rerankers, the same boundaries still apply: models must not widen the authorized set, features need provenance and versioning, and suspicious interaction logs must not automatically become ground-truth labels simply due to high volume.

## 8. Protect the interaction and score-update pipeline

### 8.1. A click needs context, not just an item ID

The server can issue an impression identifier or proof of served results, bound to the appropriate actor/session, item, search type, and expiration. Upon receiving a click, verify it belongs to a permitted context and has not exceeded contribution rules.

However, an impression token only proves a response was generated through that mechanism; it does not prove the user is an independent human or genuinely interested. Abusers can still create multiple sessions or protocol-valid searches.

Therefore, combine controls such as contribution caps per actor–item–time window, self-interaction detection, related-account clustering, and source trust levels. Rate limits purely by IP or request count cannot express an entire anti-skewing policy.

### 8.2. Deduplication must be durable and consistent with updates

A recording flow can follow:

```text
verify event and scope
→ determine event identity and contribution key
→ inside transaction: record unique valid event + required changes/outbox
→ commit
→ consumer updates features with deduplication by event identity
```

Enforce uniqueness via constraints or an equivalent mechanism. Two concurrent requests carrying the same event must not both increment the score. If a consumer redelivers a message, it must not add the score a second time either.

A fresh event ID generated client-side on each submission does not satisfy "one eligible interaction contributes once." Control both identity issuance/derivation and contribution budgets.

### 8.3. Business events must reflect true state

If ranking uses completed transactions, do not increment the feature merely because a client calls an order-creation API. Unpaid, canceled, or refunded orders must be handled according to published signal definitions.

Signal adjustments should carry identities and audit trails so retries do not double-subtract or double-add. If features are computed asynchronously, track the timestamp, window, and data version used; search responses must not mutate authoritative business features merely because a page is reloaded.

A spike in interactions can represent genuine demand. Anomaly detection should support investigation and bounded influence per policy, rather than treating every surge as fraud.

## 9. Privacy, hidden fields, and inference from scores

### 9.1. Do not use secret fields to answer arbitrary public queries

If users are not allowed to read internal audit notes yet can search for a word in those notes and observe a document jump to the top, ranking becomes an inference channel.

Specify which fields are permitted to participate in matching, scoring, highlighting, suggestions, and explanations for each search type. Omitting a field from `_source` does not prove it exerts no influence over those paths.

Diagnostic responses such as explanations or feature breakdowns can reveal internal field names, values, or logic. Expose only what aligns with permissions; investigation logs also require corresponding access controls.

### 9.2. Document filtering does not automatically isolate all relevance statistics

Elastic notes that document-level security does not alter the global index statistics used for relevance; out-of-scope documents are withheld from results, yet scores can still depend on broader statistics. See [Elastic — Controlling access at the document and field level](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level).

Thus, never promise that adding or editing out-of-scope data cannot change scores or ordering simply because a tenant filter or DLS is present. If the product requires that level of isolation, evaluate separating corpora, features, and index architecture, along with dedicated testing.

Hiding numeric scores reduces one observation vector but does not inherently eliminate all order-based inference. Conversely, a slight score shift does not automatically prove specific content leakage; a threat model and controlled experiments are required.

## 10. Caching, pagination, and ranking configuration

### 10.1. Caches must preserve scope and policy

Caching solely by text query can serve tenant A's results to tenant B or serve ordering from a retired policy. Keys and invalidation must reflect every factor that alters the result set or ordering: tenant, actor or permission scope, normalized query, filters, sort, policy/model version, and relevant signal data by design.

Never let a client parameter like `rankingVersion=experimental` arbitrarily select an internal test policy. For A/B experiments, the server assigns participation via managed mechanisms while preserving all security invariants.

### 10.2. Changing scores can cause duplicate or missing items across pages

Popularity or model updates between two pages can alter ordering. A cursor holding `_score` and ID does not freeze the entire ranking across multiple requests.

Define a clear contract: which fluctuations a live list tolerates, or whether a traversal retains a snapshot of candidates, features/policy, or computed order. If a token is bound to a specific ranking session, never silently drop that binding upon expiration and splice a new ordering onto old pages.

A tie-breaker guarantees deterministic ordering on equal scores, but does not solve shifting scores. In particular, never use paging through top search results as proof that all required business objects were inspected.

### 10.3. Configuration changes are a sensitive write path

Control permissions for updating weights, features, synonyms, or priority lists. Log who made changes, why, and the version; prepare rollback paths if a change causes unintended effects.

Do not rely on keeping the entire algorithm secret as your primary defense. Feature write controls, candidate eligibility bounds, and influence budgets must hold even when users know how the system works.

## 11. Testing logic attacks against ranking

### 11.1. Establish an oracle before comparing ranks

Prepare fixtures containing:

- Two tenants and multiple actors with distinct read scopes.
- Valid items, unapproved items, and items unreadable by the actor.
- Genuinely matching content, keyword-stuffed content, and spoofed verification labels.
- Features from verified sources, duplicate events, and ineligible events.
- If priority tiers are used, items across multiple tiers with varying soft scores.

Every negative case needs a positive control: identical authentication, valid body, and real pipeline where eligible data searches or contributes signals per contract. Returning empty responses for every query proves neither safety nor utility.

Do not assert exact `_score` values alone, as scores can vary with corpus, analyzer, or engine version. Prefer assertions over the permitted set, mandatory ordering relations, bounded influence ranges, and committed feature states.

### 11.2. Test matrix

| Scenario | Test method | Oracle |
| --- | --- | --- |
| Boost forbidden object | Make another tenant's document strongly match | Unauthorized document never returned |
| Manipulate DSL | Send `script_score`, `boost`, or uncontracted internal field names | Rejected or ignored per API; policy structure unchanged |
| Keyword stuffing | Repeat terms in editable fields | Does not alter verification flag or priority tier; impact stays within defined cap |
| Spoof verification | Send text "VERIFIED" or corresponding property via content API | Does not update authoritative verification status |
| Click replay | Same event multiple times, including concurrently | At most one valid contribution |
| Burst beyond budget | Generate many events inside one limit window | Accepted feature never exceeds contribution policy |
| Consumer redelivery | Redeliver the same message | Feature is not double-added or double-subtracted |
| Malformed data | Negative, out-of-bounds, or non-finite feature | Error/fallback obeys contract without broadening access |
| Bypass priority tier | Lower-tier item given maximum soft score | Never ranks above higher tier when policy enforces that boundary |
| Lagging index ACL | Revoke ACL at source before index updates | Satisfies chosen revocation SLA; stale index is not perpetual authority |
| Cross-actor cache hit | Actor A warms cache, then B searches same text | B receives neither A's dataset nor feature explanations |
| Secret field | Modify a non-searchable field | Zero impact per published field/architecture contract |
| Next page after score shifts | Update popularity between two requests | Behavior matches live/snapshot mode without overpromising |

For keyword stuffing, avoid asserting "absolute rank must never change" if that content is a legitimate relevance signal. Assert the boundaries instead: forbidden documents remain excluded, authoritative fields remain unchanged, and a single signal never exceeds its permitted influence.

### 11.3. Verify post-commit effects as well

For replays or asynchronous events, read back the ledger, receipts, accepted contributions, and features via an independent observation path. Counting HTTP `200` responses or mock invocations does not prove real counters are accurate.

Fix clocks, policy versions, and fixtures when testing time windows. Use barriers or latches to coordinate concurrent requests rather than relying on sleeps to induce races. When needed, drain relevant outboxes with a controlled consumer before asserting results.

Assertion template for a tiered priority policy:

```java
assertThat(rank(lowPriority, maximumAllowedSignals, policy).softScore())
    .isBetween(0.0, 1.0);

List<RankKey> ordered = Stream.of(
        rank(lowPriority, maximumAllowedSignals, policy),
        rank(highPriority, minimumAllowedSignals, policy))
    .sorted(RANK_ORDER)
    .toList();

assertThat(ordered.get(0).id()).isEqualTo(highPriority.id());
```

This tests only the ranking function. It must be complemented by tests covering queries, feature write permissions, and the interaction pipeline; it does not replace those layers.

## 12. Detecting, investigating, and remediating impact

Useful telemetry includes feature growth rates, impression/click ratios relative to eligible business outcomes, deduplicated event counts, rank jumps following content edits, and contribution concentration across related actor groups.

For suspicious shifts needing investigation, record request/correlation IDs, a data-policy-compliant query fingerprint, ranking policy version, feature version, and reasons why limits triggered. Never log sensitive raw queries, tokens, or unauthorized document contents merely to reconstruct a leaderboard.

When forged signals are detected, disable affected features, recompute from verified ledgers, or roll back to an earlier policy under managed procedures. Do not hand-patch individual document scores while ignoring the faulty source, because the next worker run may overwrite them back.

If ranking queries grow expensive, cap text length, filter counts, supported fuzziness/regex/scripts, rerank candidate counts, and cost per actor/tenant. Cost controls must never trigger fallbacks to queries lacking authorization predicates.

A good bug report describes the broken boundary, for example:

```text
Case: REPLAYED-CLICK-PROMOTES-ITEM
Policy: ranking-v12, one contribution per eligible impression
Fixture: item I-7, actor A, valid impression E-9
Action: replay identical E-9 concurrently from two requests
Observed: ledger records one event, but accepted counter increments twice
Impact: popularity feature inconsistent with valid evidence
Expected: one contribution, one reconcilable feature update
```

Conclusions rely on committed features and ledgers, not solely on I-7 temporarily appearing first in a single query.

## 13. Practical exercise

A system currently has the following rules:

```text
- Search API forwards raw client JSON directly to the engine.
- Tenant is placed inside should with a very high boost.
- Suppliers can update title, tags, verified, and popularity.
- Every POST /click increments popularity by one.
- All results use score = textScore + popularity.
- The Order button pulls price and state from the search result DTO.
```

Redesign it following these steps:

1. Define the mandatory candidate set and the authoritative source for each condition.
2. Narrow the search request contract, content-editing permissions, and feature-editing permissions.
3. Choose how to bound popularity's influence and protect verification labels.
4. Design event identity, concurrent deduplication, and reconcilable contribution budgets.
5. Define oracles for keyword stuffing, replays, and cross-tenant caches.
6. Redesign the order command to verify authoritative data, price, state, and current permissions.
7. If multi-stage reranking or pagination is used, specify which set and policy version apply at each stage.

Anti-ranking-manipulation works when the system knows who can alter each signal, caps that signal's influence, and keeps ranking strictly within established authorization and business-rule boundaries.
