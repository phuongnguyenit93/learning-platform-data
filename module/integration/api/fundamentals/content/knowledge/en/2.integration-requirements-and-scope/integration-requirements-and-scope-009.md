# Balancing Generality, Simplicity, and Extensibility

In integration API design, both extremes create long-term costs: building an API tailored solely to today's screen forces a new endpoint for every new consumer, while building a "do-everything" interface with dozens of parameters, modes, and implicit rules leaves no client fully understanding it. Effective design sits where the contract is **general enough for confirmed needs, simple enough to use and operate properly, and bounded cleanly so it can extend as needs evolve**.

This lesson belongs to the **Defining Integration Requirements and Contract Scope** chapter of module `INTEGRATION_API_FUNDAMENTALS`. Viewing APIs as communication contracts between systems, the goal is learning to pick the right abstraction level, control scope, weigh compatibility, security, reliability, and performance, and make defensible, verifiable decisions.

## 1. Three Goals That Often Pull in Different Directions

Before discussing endpoints or payloads, distinguish these three properties precisely.

| Property | Design Question | Sign of Achievement | Common Misconception |
|---|---|---|---|
| **Generality** | Can one contract serve multiple needs sharing the same essence? | Multiple consumers use the same resource and operation semantics without bespoke branches | "Adding tons of parameters makes an API general" |
| **Simplicity** | Can consumers understand, call, test, and handle errors with reasonable effort? | Clear fields, error codes, rules, and workflows; few exceptions | "Fewer lines of code or fewer endpoints equals simple" |
| **Extensibility** | When new needs emerge, can systems and contracts evolve under control? | New functionality can be added without repeatedly breaking existing clients | "Defining a `data: any` field is good extensibility" |

For example, a `POST /v1/query` endpoint taking "table name, column list, and conditions" looks syntactically general, yet forces clients to learn internal storage layouts and makes authorization hard. Conversely, an API returning just `"12"` for a stock display screen has few fields yet lacks units, data source, and update timestamp.

**Generality does not inherently oppose simplicity:** a well-named, stable resource model can serve multiple consumers while staying easy to learn. Trouble usually comes from generalizing **before sufficient evidence of shared semantics exists**.

### Contract Scope Is Not Whole-System Scope

An internal system may manage cycle counts, transfers, reservations, demand forecasting, and pricing. A stock lookup API for partners only needs to expose a subset of that functionality. "The system has the data" does not mean "the API must expose all of it."

Integration scope must define clearly:

- **Who uses it:** website, POS, B2B partners, internal services, or external organizations.
- **What they need to do:** check sellable availability, reserve stock, update counts, or reconcile?
- **Which data:** SKU ID, location, quantity, unit, update timestamp.
- **Which constraints:** access permissions, call frequency, latency, freshness, error and retry rules.
- **Out of scope for this release:** other business actions, arbitrary queries, analytical reports, or two-way sync unless explicitly requested.

## 2. Gathering Evidence from Integration Needs Before Picking Abstraction Level

Suppose a company wants to expose **inventory availability by product and location**. Two confirmed consumers are the e-commerce website and POS system; a B2B partner may appear later. This is an **illustrative scenario**, not real requirements from any specific company.

Initial needs analysis table:

| Question | Website | POS | Contract Impact |
|---|---|---|---|
| What is looked up? | Sellable stock for a SKU at fulfillment location | Sellable stock for a SKU at store | Can share "availability by SKU and location" concept |
| Which data is needed? | Available quantity, update timestamp | Available quantity, update timestamp | Return a shared representation rather than app-named variants |
| At what frequency? | Driven by page views / orders | Driven by item scans | Measure traffic instead of guessing |
| How are errors handled? | Must not show "0 in stock" when source fails | Must not allow overselling due to misread errors | Distinguish out-of-stock from inability to fetch data |
| Need bulk lookups? | Not yet confirmed | Not yet confirmed | Leave batch queries out of the initial contract |
| Need hold management? | Handled separately in checkout | Handled separately in checkout flow | Do not mix reservation mutations into a read-only endpoint |

Both consumers share **overlapping business needs** for lookups. That signals generalizing the *meaning* of the resource; there is no evidence yet for building an arbitrary query engine for all warehouse problems.

Ask stakeholders scenario-based questions:

1. "When a SKU does not exist, how must your screen behave?"
2. "If the inventory system temporarily fails to respond, what should you display and may orders still be placed?"
3. "Do you need stock for one store, one region, or all warehouses? What rules govern aggregation?"
4. "In one user action, do you look up one SKU or many? Do you have call-volume metrics?"
5. "When adding a new sales channel, what must stay identical and what may differ?"

Answers distinguish **confirmed requirements**, **assumptions to verify**, and **future possibilities**. Simply mentioning a possibility in a meeting does not automatically put it in API scope.

## 3. Three Designs for the Same Need

### Option A — Overly Consumer-Specific APIs

```http
GET /v1/website/stock/SKU-51
GET /v1/pos/quantity/SKU-51?store=HN-01
```

Two endpoints serve nearly identical info yet differ in paths, fields, and errors. If both read the same underlying inventory, developers easily duplicate logic and introduce channel discrepancies.

This option fits only when website and POS **genuinely have different business contracts**—for instance, one exposes only "orderable" boolean while the other computes counter-level hold rules. Never split endpoints merely because two apps exist.

### Option B — Appropriately General Resource API

```http
GET /v1/products/SKU-51/availability?locationId=HN-01 HTTP/1.1
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "sku": "SKU-51",
  "locationId": "HN-01",
  "availableQuantity": 12,
  "unit": "piece",
  "asOf": "2026-11-20T09:15:00Z"
}
```

This endpoint describes **inventory availability for a SKU at a location**, independent of app names. Assume the contract states:

- `availableQuantity` is the **committable sellable quantity** per agreed rules, not necessarily total physical shelf count.
- `unit` is the unit of measure; here `piece` means individual units, and quantities must be non-negative integers.
- `asOf` is the timestamp of the underlying stock data used in calculation, **not merely when the API sent the response**.
- `locationId` is a location authorized for that consumer, not an internal table key clients may enumerate.
- `Cache-Control: no-store` prevents HTTP caching of responses; this header **does not guarantee real-time data by itself**. Freshness still depends on stock update pipelines and business policies.

Even with complex internal warehouse mechanics, the API exposes only what clients need. When a third consumer arrives with the same need, it can reuse this contract.

### Option C — Overly General Query Endpoint

```http
POST /v1/data/query HTTP/1.1
Content-Type: application/json

{
  "entity": "inventory",
  "select": ["sku", "location", "available", "costPrice"],
  "filter": {
    "field": "sku",
    "operator": "=",
    "value": "SKU-51"
  },
  "join": ["warehouses", "reservations"],
  "sort": [{"field": "available", "direction": "desc"}]
}
```

This example **intentionally illustrates a risky design**, not a recommended pattern. The provider must build an expression parser, field- and join-level authorization, costly-query guards, schema stability, and sprawling error handling. Consumers are forced to learn internal entity names, fields, and relationships.

A general query API can belong in a dedicated data-analytics product where a query language and governance are **core requested value**. It is rarely a sensible starting point for simple per-SKU stock lookups.

### Comparing the Options

| Criterion | A — Per-App Endpoints | B — Business Resource API | C — General Query API |
|---|---|---|---|
| Initial understanding & build | Easy per individual app | Easy when apps share semantics | Complex due to query language |
| Reuse across consumers | Low with duplicated contracts | High within availability lookup scope | Broad syntax, yet potentially ambiguous business semantics |
| Authorization control | Per endpoint | Per resource/location | May require per-field, per-join, per-expression authz |
| Performance predictability | Easier, though logic duplicates | Easy to bound parameter sets | Hard with arbitrary queries |
| Cost of change | Multiple copies drift apart | Depends on stable resource semantics | Leaks storage dependencies with wide blast radius |
| Fit for illustrative need | Limited | **Sensible initial choice** | Overkill without confirmed analytics demand |

**Why choose Option B:** it fits **both confirmed consumers and business rules**, keeps clear bounds for reliability, and allows evidence-based extension. Not because B is universally superior for every system.

## 4. Simplicity From the API User's Perspective, Not Just Implementation

An API can look brief in server code yet be painful to use because rules are unclear. Consider:

```http
GET /stock?x=SKU-51&y=HN-01&mode=3
```

Clients must ask what `x`, `y`, and `mode=3` mean, which errors map to which cases, and how long results stay accurate. Simplicity means **minimizing guesses every consumer has to make**.

Practical ways to cut complexity:

- **Domain-aligned naming:** `availableQuantity` is clearer than `q` or `value`; `locationId` beats `x`.
- **Few modes with consistent semantics:** avoid overloading one endpoint with unrelated behaviors via `mode` or `action`.
- **Values with units and timestamps:** quantities, money, durations, percentages, and enums must carry published meanings.
- **Clear required vs. defaulted optional params:** optional parameters must not yield outcomes driven by hidden server assumptions.
- **Actionable errors:** distinguish valid zero stock from missing permissions, malformed requests, or unavailable upstream sources.
- **Do not leak internal concepts:** clients should not need class names, DB tables, queue names, or internal service call orders.

Sometimes **two small endpoints with crisp responsibilities** are simpler than one endpoint with ten branches. For instance, *reading availability* and *reserving stock* carry distinct business effects; keeping them separate clarifies permissions, idempotency, and transactions.

## 5. Generalizing the Right Commonality: Semantics First, Mechanics Second

Sustainable generalization never starts by dumping all attributes and methods together. It starts from **a concept sharing the same meaning across consumers**.

For example, when website and POS both ask "how many units of this SKU can we sell at this location?", the API can expose an `availability` resource. However, if a B2B partner asks "how many units can be delivered by a future target date, counting inbound shipments?", that question carries **different semantics**: it needs supply forecasting, transit times, and supply constraints. Reusing `availableQuantity` for that new meaning without changing the contract misleads existing clients.

Signs that call for a **separate capability** instead of adding flags to an existing endpoint:

| Signal | Design Consequence |
|---|---|
| Fundamentally different business rules | Separate resource/operation so semantics stay unambiguous |
| Sharply different permissions or sensitivity | Separate contract or authorization boundary rather than client-side field hiding |
| Very different SLOs, data sources, or lifecycles | Consider splitting operations to control failures and load |
| Shape tailored strictly to one UI | Evaluate a BFF/adapter instead of bloating the core API |
| New need preserves meaning, just adds descriptive fields | Consider compatible representation expansion |

**Not every difference warrants a new endpoint.** Filtering by `locationId` is a variation of the same concept if locations obey identical rules; "projected stock next week" likely merits its own forecast resource.

## 6. Extensibility Starts at the Boundary Between Contract and Internals

Extensibility does not require a generic framework. Often it simply means decoupling the public API layer from internal processing and storage.

```mermaid
flowchart LR
  subgraph Consumers["Current and Future Consumers"]
    W["Website"]
    P["POS"]
    B["B2B Partner"]
  end
  W --> API
  P --> API
  B -. "If same semantics" .-> API
  API["API Contract<br/>availability + schema + errors"] --> APP["Lookup Use Case<br/>authz and rule checks"]
  APP --> DOMAIN["Available stock calculation rules"]
  DOMAIN --> ADAPT["Data source adapter"]
  ADAPT --> ERP["Current ERP / WMS"]
  ADAPT -. "Can add" .-> NEW["Other inventory sources"]
```

The diagram shows two independent evolution paths:

- **Internal changes:** swapping ERPs, adding a WMS, tuning caches, or changing stock formulas. If published meanings and data hold steady, consumers need zero changes.
- **New consumers:** can adopt the existing contract if asking the same business question, or request a separate resource/capability if semantically distinct.

A clean response DTO acts as an exposure filter. Never return raw ORM entities or full ERP structures "just in case for the future." Doing so binds clients to fields that carry no support guarantee.

### Extending Along Concrete Seam Points

| Future Confirmed Need | Extension Path to Evaluate | Why |
|---|---|---|
| Add `freshness` or optional descriptive field | Add response field if current clients tolerate unknown fields and meaning is clear | Preserves existing semantics |
| Look up 50 SKUs at once | Add bounded batch endpoint with dedicated schema | Cuts N requests while capping processing cost |
| Multiple stock sources | Add internal adapter/config, keeping contract steady under same availability definition | Hides source system topology |
| Forecast stock by delivery date | Design a new capability after business analysis | Avoids warping existing `availableQuantity` semantics |
| Sync stock changes over time | Evaluate webhooks/events or polling per integration profile | Communication and reliability needs differ from lookups |
| One partner wants custom fields | Check for a shared domain contract or standardized metadata | Keeps `extensions: any` from becoming an ungoverned backdoor |

Never pre-build every conceivable "extension point." An extension point helps only when governed by **rules on who adds fields, valid schemas, versioning, and security policies**.

## 7. Protecting Compatibility While Extending

A contract is more than JSON shape. It includes URIs, HTTP methods, schemas, field semantics, permissions, error codes, and behaviors clients depend upon. You can rewrite internals without touching consumers; conversely, keeping the exact endpoint while silently changing quantity formulas can break integrations.

| Change Type | Risk to Existing Clients | Considerations |
|---|---|---|
| Add optional response field | Usually low if clients ignore unknown fields; not guaranteed for strict parsers | Verify contract and consumer behavior before release |
| Add optional request field | New servers accept it, yet old servers may reject new requests | Roll out server support before clients send it |
| Add enum value in response | Can break clients using exhaustive switch logic | Define fallback handling or treat as breaking |
| Rename or remove required field | High | Use transition windows or new major version |
| Change `availableQuantity` from pieces to cartons | Extreme, even though JSON remains valid | Never silently change units/semantics; introduce a new contract |
| Swap meanings of `404` and `503` | Causes wrong client UIs or retry behavior | Keep error semantics stable and tested |
| Change GET to POST with body | Breaks URLs, caching, SDKs, and callers | Add a new endpoint rather than breaking in place |

**Adding fields is not always compatible.** When consumers enforce closed schemas, byte-level signatures, or strict deserialization, seemingly additive changes can fail. Compatibility must be checked against how parties **actually consume** the contract, never inferred from format alone.

### Controlled Evolution Example

Initially:

```json
{
  "sku": "SKU-51",
  "locationId": "HN-01",
  "availableQuantity": 12,
  "unit": "piece",
  "asOf": "2026-11-20T09:15:00Z"
}
```

If users later need to know when data may be delayed, the team considers adding a `freshness` field or data-quality metadata. Before adding it, define **thresholds, calculation source, and client behavior when stale**. Adding a bare boolean `isFresh` without defining "fresh" leaves the contract ambiguous.

When major changes are necessary, maintain `/v1` and introduce the new contract under `/v2` with a migration plan. URL versioning is one option; header or media-type versioning also exist. What matters is the **notice process, parallel support, testing, and sunset timeline**, not numbering syntax.

## 8. Keeping Extensions Within Security, Performance, and Reliability Bounds

A more general API offers callers more choices. Every choice adds a guarantee to uphold.

### Security and Data Scope

If adding a `locationId` parameter, the server must **authorize the requested location**, not merely validate the token. When widening filtering, pagination, or field selection, ensure clients cannot infer other locations' data via total counts, response timings, or leaked fields.

Never expose raw database query expressions when the goal is a business API. If genuine general querying is required, constrain fields, operators, row counts, execution times, permissions, and per-query costs.

### Performance and Operational Limits

- **Single SKU:** simple endpoint, easy to cache or rate-limit as needed; yet calling hundreds of SKUs sequentially inflates network cost.
- **Batching:** cuts round trips, yet requires max item caps, result ordering rules, partial-error handling, timeouts, and request/response size bounds.
- **Filtering/sorting:** boosts expressiveness yet risks full scans or slow queries; expose only supported indexed conditions.
- **Volatile stock data:** changes rapidly; cache rules must align with business behavior. Final checkout decisions may still require live checks/holds via separate commands rather than cached GETs.

Never assume a multi-mode endpoint runs faster than independent endpoints. Measure realistic loads via p50/p95 latency, source calls, payload sizes, error rates, and operational overhead.

### Reliability and Error Behavior

`availableQuantity: 0` means **zero sellable units remain** in the queried scope. It does not mean "ERP timed out" or "unknown SKU." If the upstream source is temporarily unavailable, return `503 Service Unavailable` per published error policy rather than converting failures into 0.

| Scenario | Illustrative Response | Consumer Behavior |
|---|---|---|
| Valid SKU, out of stock | `200 OK` with `availableQuantity: 0` | Display out of stock |
| Nonexistent SKU or hidden per policy | `404 Not Found` | Do not assume orderable |
| Invalid parameter type/format | `400 Bad Request` | Fix request; do not retry verbatim |
| Consumer lacks access to location | `403 Forbidden` | Do not retry indefinitely |
| Inventory source temporarily failing | `503 Service Unavailable` | Bounded retry/backoff if contract permits |

If returning **stale data during outages**, agree beforehand on max staleness age, how staleness is signaled, and which decisions may use stale values. A server change meant to "boost availability" can cause overselling if freshness policies are omitted.

For writes like stock reservations, also settle **idempotency keys, timeouts, retries, conflicts, and delayed outcomes**. Never cram those mechanics into a read endpoint just to look "general."

## 9. Evaluation Framework Before Adding a General Feature

When someone proposes "making the API more general for future reuse," evaluate five questions before saying yes or no:

1. **What need is confirmed?** Which consumers, operations, frequencies, and acceptance conditions?
2. **Is the commonality semantic or merely structural?** Two requests may look alike while obeying different business rules.
3. **What is the cost of new generality?** Extra permissions, error branches, parameters, schema rules, cache keys, monitoring, or ops burden?
4. **What changes if we defer it?** Can an endpoint/field/adapter be added later without breaking clients?
5. **What evidence triggers extension?** Real consumer counts, batch needs, measured latency limits, legal mandates, or signed partner contracts?

A simple qualitative comparison aids team discussions:

| Criterion | Keep Focused on Current Needs | Build General Query Engine Now |
|---|---|---|
| Covers confirmed use cases | Yes | Yes |
| Time to ship | Lower | Higher if building DSL/engine |
| Cost of authz and query guards | Easy to control | Rises significantly |
| Ability to add batch later | Can add dedicated endpoint | Supported if engine built right |
| Risk of coupling to internal schema | Low with clear DTOs | High if queries expose storage model |
| Evidence of future need | Not yet | Not yet |

This table is a qualitative illustration; avoid inventing fake numerical scores to feign objectivity. For major investments, add engineering cost, operational cost, load-test effort, and consumer telemetry.

### Practical Rules of Thumb

- **Generalize confirmed shared meanings:** resource names, values, and behaviors sharing identical semantics.
- **Stay specific where business differs:** make lifecycles, permissions, data, and error conditions explicit.
- **Bound every extension:** sizes, field counts, item caps, rate limits, and permission scopes.
- **Prefer additive changes when genuinely compatible:** yet verify with consumers rather than assuming safety.
- **Separate internal flexibility from public contracts:** internal code can plug in multiple sources while presenting one steady contract to clients.

## 10. Example Short Design Decision Record

A one-page **API Decision Record** prevents misunderstandings. Here is a sample for the inventory example:

> **Decision:** V1 exposes `GET /v1/products/{sku}/availability` with required parameter `locationId`.
>
> **Problem:** Both Website and POS need sellable quantities for one SKU at one location; neither currently requests multi-SKU queries or historical stock reports.
>
> **Scope:** Read-only availability; returns `sku`, `locationId`, `availableQuantity`, `unit`, `asOf`. Excludes stock edits, holds, arbitrary joins, or full history search.
>
> **Semantics:** Non-negative integer in pieces; `asOf` is calculation data timestamp; temporary source outages return explicit errors, never `0`.
>
> **Risks:** Rapid single-SKU loops can raise load; propagation lag exists between source and API; per-location authorization must be enforced.
>
> **Options not chosen:** Per-app endpoints and a general query gateway. No data yet justifies their cost.
>
> **Revisit triggers:** Confirmed consumer need for batch lookups, distinct future-forecast semantics, or load/latency telemetry showing single-SKU lookups fall short.
>
> **Acceptance tests:** Both consumers read one schema; distinguish `0` from `503`; block unauthorized locations; verify units, timestamps, and tolerance for additive response fields.

Specific latency targets, rate limits, and freshness bounds should be filled in only after aligning with consumers and testing source systems. Decision records turn "not built yet" into a **reasoned boundary with clear revisit triggers**.

## 11. Step-by-Step Practical Design Process

```mermaid
flowchart TD
  R["Gather consumers, use cases,<br/>and success conditions"] --> S["Classify: confirmed,<br/>assumptions, future needs"]
  S --> M["Find shared business semantics<br/>and data permission boundaries"]
  M --> C["Design smallest contract<br/>sufficient for current use cases"]
  C --> V["Review schemas, errors, security,<br/>performance, and compatibility"]
  V --> T["Test with real consumers"]
  T --> D{"Meets acceptance<br/>criteria?"}
  D -->|Not yet| C
  D -->|Yes| P["Publish, observe,<br/>and log assumptions"]
  P --> N{"New confirmed<br/>need emerged?"}
  N -->|Yes| M
```

**Step 1 — Write scenarios before endpoints.** Each scenario states who calls, what decision it drives, what data it needs, and what happens when data is missing. Avoid vague goals like "need a flexible API."

**Step 2 — Find genuine commonality.** Use business domain language to identify resources. If two consumers use the same word with different rules, dig deeper.

**Step 3 — Define what is out of scope.** List unimplemented capabilities so parties never assume the API mirrors every feature of the source system.

**Step 4 — Design and test the contract.** Sample requests/responses, schemas, HTTP statuses, errors, permissions, and compatibility rules should be tested against real or realistic data.

**Step 5 — Monitor post-release.** Track new needs, integration errors, latency, call rates, cache hit ratios if applicable, and extension requests. Every new extension point should solve an observed problem.

## 12. Exercise: Distinguishing Useful Generalization from Over-Engineering

Using the inventory API example, decide whether to **keep the contract**, **extend compatibly**, **add a separate capability**, or **defer implementation**. Justify via semantics, cost, and compatibility.

**Scenario 1.** A new retail store wants to query SKU and `locationId` under the same rules, authorized for its own location.

**Scenario 2.** The website needs to look up 80 SKUs on category pages; measured call counts and latency show single-SKU calls cause too many round trips.

**Scenario 3.** A partner wants monthly historical stock and projected availability for future delivery dates.

**Scenario 4.** Developers propose adding `filterLanguage` accepting arbitrary expressions "to avoid writing new APIs later," with no consumer requesting it.

**Scenario 5.** The API plans to add `sourceName` to responses for observability, yet an existing client uses a closed schema and rejects unknown fields.

**Scenario 6.** The ERP times out; someone proposes returning `200 OK` with `availableQuantity: 0` so "clients won't error."

### Suggested Answers

1. **Keep the contract:** same business rules and request shape. Grant configuration/access for the new location per policy; no per-store endpoint needed.
2. **Add a separate batch capability backed by metrics:** e.g., a batch lookup endpoint with SKU limits, per-item error definitions, and response bounds. Keep the single-SKU endpoint so existing consumers do not have to migrate immediately.
3. **Add a separate capability after analysis:** future forecasts carry different semantics and data quality from current availability; do not distort `availableQuantity`.
4. **Defer implementation:** lacks usage evidence; arbitrary expression engines spike authorization, parsing, and resource-guard costs.
5. **Test and prepare compatibility:** an additive response field can break closed-schema clients. Coordinate client updates or apply proper versioning.
6. **Never equate errors with 0:** out-of-stock is a valid business outcome; source failure is an unknown state. Return appropriate errors, or serve stale data only under an explicit contract accepted by consumers.

## 13. Checklist Before Locking In API Scope

- [ ] **Confirmed** consumers and business scenarios are documented.
- [ ] Exposed resources, operations, and data have **clear shared semantics**.
- [ ] Unsupported capabilities are stated explicitly with rationale and revisit conditions.
- [ ] No direct coupling to internal table names, classes, workflows, or storage schemas.
- [ ] No mode flags or general query languages without verified demand.
- [ ] Request/response schemas, units, timestamps, optional fields, and errors are defined.
- [ ] Access permissions, rate limits, freshness, and source-outage behavior have been weighed.
- [ ] Extension plans do not silently alter field meanings or break older consumers.
- [ ] Consumer acceptance tests and observability signals exist to guide future reviews.

Balancing these three goals is a discipline of **deciding from known integration needs, keeping business boundaries crisp, and leaving a controlled growth path**. A good API need not predict every future feature; it must solve today's problem with a contract stable enough, clear enough, and ready to evolve when new evidence arrives.