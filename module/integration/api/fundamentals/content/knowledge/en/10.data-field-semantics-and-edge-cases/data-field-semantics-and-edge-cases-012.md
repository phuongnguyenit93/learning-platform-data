# Specifying Accuracy, Freshness, and Provenance of Returned Data

An API returning `availableQuantity: 12` does not automatically mean the warehouse **currently holds exactly 12 sellable units at the moment the client receives the response**. That figure could come from a snapshot 15 minutes old, a lagging read replica, rounding, or partially synchronized systems. If consumers do not know the data's **accuracy**, **freshness**, and **provenance**, they can make wrong business decisions despite receiving `200 OK` and valid JSON.

In **INTEGRATION_API_FUNDAMENTALS**, an API is a **communication contract between systems**: beyond defining requests, responses, and schemas, it must align on data semantics, trust boundaries, error handling, and compatibility. This lesson belongs to the **Data Field Semantics and Edge Cases** chapter. We use a running example: a commerce application querying an inventory API for **available stock** to decide whether to accept an order.

All endpoints, time policies, quantities, source identifiers, and thresholds in this lesson are **illustrative design examples for learning**, not universal SLAs or rules for every API.

## 1. Three Questions Every Critical Datum Must Answer

| Dimension | Question Consumers Must Answer | Example for `availableQuantity` |
| --- | --- | --- |
| **Accuracy, precision, and uncertainty** | Is the value semantically exact, in the right unit, at the right resolution, and how reliable is it? | `12` is an integer count of sellable units based on `onHand - reserved - damaged`, not a forecast. |
| **Freshness** | As of what instant does the value reflect reality? Is it fresh enough for the current decision? | Stock observed at `09:00Z`, response generated at `09:00:05Z`; consumer requires data no older than 30 seconds. |
| **Provenance / lineage** | Which system produced the value and what calculations/transformations did it pass through? | `inventory-ledger` is the authoritative source, aggregated by `availability-service`, snapshot `snap-7842`. |

These three dimensions are **independent**. Data can be brand-new yet wrong (faulty sensor or wrong unit mapping); perfectly accurate to the ledger yet stale (end-of-day snapshot); or stamped with a fresh timestamp without a trustworthy origin.

### 1.1. Reading a Context-Free Response

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-101",
  "availableQuantity": 12
}
```

The consumer still cannot tell:

- Does `12` mean individual units, boxes, or pallets? Does it deduct reserved stock or count in-transit stock?
- Was the figure recorded by the warehouse ledger, predicted by a model, or manually entered?
- When was it computed: on warehouse update, during sync, or when the API generated the response?
- Which warehouse is this for—one default warehouse or all warehouses?
- If the source is down, does the API silently serve stale cached numbers?
- What is the maximum allowed lag and how is insufficient freshness signaled?

None of those questions are answered by `Content-Type` or status `200`.

### 1.2. A Response with Clear Context

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Date: Fri, 27 Nov 2026 09:00:05 GMT
ETag: "wh-hcm-sku101-snap7842"

{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12,
  "unit": "each",
  "quantityType": "observed",
  "dataQuality": {
    "status": "current",
    "asOf": "2026-11-27T09:00:00Z",
    "generatedAt": "2026-11-27T09:00:05Z",
    "source": {
      "system": "inventory-ledger",
      "kind": "authoritative",
      "snapshotId": "snap-7842"
    },
    "computation": "on_hand_minus_reserved_and_damaged"
  }
}
```

In this illustrative contract, `asOf` indicates the **source snapshot instant**, while `generatedAt` indicates **when the API assembled the representation**. `source.system` and `computation` clarify provenance. `quantityType: "observed"` clarifies this is not a forecast. `unit: "each"` defines the unit.

This **does not automatically guarantee absolute accuracy**: even with full timestamps and source metadata, measurement methods, formulas, sync pipelines, and data checks still need verification. Metadata helps consumers **evaluate** data; it does not replace source data quality.

## 2. Accuracy: Separating Correctness, Resolution, and Certainty

In API documentation, “accuracy” and “precision” are often conflated across multiple concepts. To avoid ambiguity, distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Semantic correctness** | Field measures the right entity, rule, and published unit. | `availableQuantity` means orderable units, not total stock receipts. |
| **Accuracy** | How close the value is to reality or an authoritative reference under the chosen verification method. | Discrepancy between reported stock and physical cycle count. |
| **Precision / resolution** | Smallest unit or digit count the measurement, storage, and API reliably express. | Weight measured to `0.01 kg`, not `0.000001 kg`. |
| **Uncertainty** | Quantified margin or interval of uncertainty when empirically grounded. | Sensor temperature `25.0 ± 0.5 °C` per measurement method. |
| **Confidence** | Calibrated probability that a forecast/estimate holds under published model and window rules. | `0.85` on-time delivery probability for a validated forecast. |
| **Completeness** | Whether all required data slices are covered. | Report covers 9/10 warehouses; one warehouse is offline. |

**More digits do not prove higher accuracy.** If a scale has 0.1 kg resolution, returning `27.123456` does not make the weighing more accurate. If the source ledger recorded stock wrongly, rounding cleanly to two decimals will not fix the data.

### 2.1. Define Fields by Unit and Formula

Suppose the inventory API publishes:

```text
availableQuantity
  type: integer
  unit: each
  scope: warehouseId + sku
  definition: max(0, onHand - reserved - damaged)
  observation: warehouse ledger snapshot
  negative values: never returned; backorder status represented via separate field
  nullable: false when dataQuality.status = current
```

This is an **application-specific definition**, not a universal inventory formula for every company. Other systems might subtract `allocated`, add eligible in-transit stock, or expose negative stock. Contracts must state the formula **along with update rules and business boundaries** so consumers never invent interpretations.

Never expose `quantity: 12` without stating which warehouse, which unit, and whether it is **physical stock, available stock, forecast, or confirmed allocation**.

### 2.2. Decimals, Money, and Rounding

For money, weight, FX rates, probabilities, or sensor readings, schemas must state **units, scale, rounding rules, and valid ranges**:

```json
{
  "unitPrice": {
    "amount": "125000.00",
    "currency": "VND"
  },
  "measurement": {
    "value": "27.35",
    "unit": "kg",
    "resolution": "0.01"
  }
}
```

Representing decimals as **constrained strings** is a solid choice when decimal digits must survive across programming languages; another option is **integer minor units**. Never casually use binary floating-point numbers for critical financial math and treat JSON `number` as proof against rounding bugs.

When using decimal strings, publish the regex/format, decimal separator, max scale, value bounds, units, and invalid-character handling. For money, an **ISO 4217 code** identifies the currency yet does not define your business's rounding, FX, or tax rules.

### 2.3. Estimates Must Be Explicitly Labeled

Example delivery ETA produced by a forecasting model:

```json
{
  "estimatedDelivery": {
    "expectedAt": "2026-11-29T08:00:00Z",
    "kind": "forecast",
    "predictionGeneratedAt": "2026-11-27T09:00:00Z",
    "interval": {
      "earliest": "2026-11-29T05:00:00Z",
      "latest": "2026-11-29T12:00:00Z"
    },
    "methodVersion": "eta-model-2026-11"
  }
}
```

The interval above is an **example**, not a statistical confidence interval unless defined by the contract. If exposing `confidence: 0.9`, state the **exact event**, calibration methodology, and **dataset/time window**. Never fabricate an arbitrary “99% confidence” number just to make responses look precise.

### 2.4. Zero, `null`, and Unknown

An error-prone edge case:

```json
{"availableQuantity": 0}
```

means the API **knows** available stock is zero under current rules, whereas:

```json
{
  "availableQuantity": null,
  "dataQuality": {
    "status": "unavailable",
    "reason": "source_timeout"
  }
}
```

means **stock is unknown** or cannot currently be supplied. Never turn “failed to fetch stock” into `0` if doing so leads consumers to confuse “out of stock” with “no data”. Similarly, an empty array may mean “no results” or “query unavailable” depending on the contract—distinguish them clearly.

## 3. Freshness: Timestamps Must Name Which Event They Describe

Adding a generic `timestamp` field is not enough. Data flowing across multiple layers acquires several distinct timestamps:

```mermaid
sequenceDiagram
    autonumber
    participant W as Source Warehouse System
    participant S as Sync / Replica
    participant A as Aggregation API
    participant C as Client
    W->>W: Actual stock recorded at 09:00:00Z
    W-->>S: Event/snapshot 09:00:00Z
    Note over S: Processed and saved at 09:00:03Z
    C->>A: GET inventory at 09:00:05Z
    A->>S: Read replica
    S-->>A: Snapshot asOf 09:00:00Z
    A-->>C: 200, generatedAt 09:00:05Z
    Note over C: Fresh generatedAt does not mean fresh source data
```

### 3.1. Temporal Fields Serve Different Questions

| Field / Concept | Question Answered | Illustrative Rule |
| --- | --- | --- |
| `eventOccurredAt` | When did the business event happen? | Occurrence time at source; may arrive late. |
| `sourceUpdatedAt` | When was the source record last modified? | Record update time; **does not verify whole-snapshot freshness**. |
| `measuredAt` / `observedAt` | When did the physical measurement or observation happen? | Useful for sensors/telemetry; never confuse with ingestion time. |
| `asOf` | Up to what instant does the returned dataset reflect state? | Snapshot/watermark instant per source and sync policy. |
| `ingestedAt` | When did the system receive/store data from the source? | Tracks intake timing, not source freshness. |
| `processedAt` | When did the transformation pipeline finish? | Diagnoses processing latency. |
| `generatedAt` | When was the API representation constructed? | Can be brand-new even when backed by an old snapshot. |
| `expiresAt` / `validUntil` | Until when is the data/usage considered valid? | Requires enforcement and explicit boundary rules. |

Responses do not need to carry **all** of these fields. For critical values, include at least **the timestamp needed for consumers to assess freshness** and document it in the schema. If no reliable source timestamp exists, report `unknown` instead of faking `asOf = now`.

### 3.2. How Is Freshness Computed?

If `asOf` is published reliably, data age at the client's decision instant can be estimated as:

```text
dataAge ≈ decisionTime - asOf
```

Yet this math **is not infallible** if source and client clocks skew, snapshot lag is excluded from `asOf`, or responses pass through caches. Specifically:

- `generatedAt` measures only the age of the API representation, not the age of source observations.
- If `asOf` is a **stream watermark**, document what the watermark guarantees regarding processed events, late arrivals, and historical corrections.
- When a response combines multiple sources with differing timestamps, a single global `asOf` must never imply **all fields** are equally fresh.
- When clocks cannot be synchronized tightly across sources, document skew tolerances or use per-source versions/sequences for ordering.

### 3.3. Example Maximum-Freshness Policy

An illustrative contract might state:

> “For `GET /v1/warehouses/{warehouseId}/inventory/{sku}`, the provider returns `dataQuality.asOf`. When `dataQuality.status = current`, source snapshot age at provider evaluation time is **at most 30 seconds** per the system's managed clock. Otherwise, the provider reports `stale` or returns an error depending on query mode.”

This is far stronger than promising “the API is always real-time” because it states **source, threshold, evaluation point, and violation behavior**. The 30-second threshold is illustrative; payments or cycle counts may require different policies.

### 3.4. Explicit Freshness Statuses

```json
{
  "sku": "SKU-101",
  "warehouseId": "WH-HCM",
  "availableQuantity": 12,
  "dataQuality": {
    "status": "stale",
    "asOf": "2026-11-27T08:40:00Z",
    "generatedAt": "2026-11-27T09:00:05Z",
    "reason": "replica_lag",
    "source": {"system": "inventory-ledger"}
  }
}
```

Example enum:

| `dataQuality.status` | Contract Meaning | What Should Consumers Do? |
| --- | --- | --- |
| `current` | Data meets the **published freshness threshold** | Use within contract scope; still validate accuracy, auth, and business state. |
| `stale` | Prior value exists, yet **fails freshness threshold** | Use only where stale data is acceptable; never auto-confirm transactions. |
| `unavailable` | No reliable value can be returned right now | Never coerce to 0; notify or switch flows per contract. |
| `unknown` | Freshness cannot be determined or source lacks trusted timestamp | Avoid for decisions requiring guaranteed freshness. |

This is an **illustrative API enum**, not a standard HTTP status set. Never treat `current` as “guaranteed 100% accurate”; it only states the data **meets the defined freshness policy**.

## 4. HTTP Metadata Does Not Replace Source Data Freshness

HTTP provides useful headers, provided you understand **their scope**.

| HTTP Metadata | Primary Meaning | Do Not Infer |
| --- | --- | --- |
| `Date` | When the HTTP message was generated per HTTP semantics | Business data was observed right now. |
| `Age` | Estimated time response has lived in an HTTP cache | Source snapshot age equals `Age`. |
| `Cache-Control: max-age=...` | Freshness of the **cached HTTP response** per HTTP caching rules | Physical stock only expires after `max-age` or stays valid while cached response is fresh. |
| `ETag` | Validator for the selected representation | ETag is a source timestamp or accuracy certificate. |
| `Last-Modified` | Last modification time of representation per origin | Every field in the response was measured at that instant. |
| `Vary` | Request headers affecting cache key selection | Automatically solves caching of private/sensitive data. |
| `Retry-After` | Suggested wait time/instant before retrying in applicable contexts | Data will definitely be fresh and accurate after that wait. |

### 4.1. Two Different Kinds of “Freshness”

Consider this response:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 09:00:05 GMT
Cache-Control: private, max-age=20
ETag: "snap-7842"
Content-Type: application/json

{
  "availableQuantity": 12,
  "dataQuality": {
    "asOf": "2026-11-27T08:59:30Z",
    "generatedAt": "2026-11-27T09:00:05Z",
    "status": "current"
  }
}
```

`max-age=20` tells eligible caches the response may be considered **fresh for 20 seconds under HTTP caching rules**; it **does not mean source inventory is at most 20 seconds old**. At response generation time, the snapshot is already 35 seconds old. If the API promises a 30-second threshold, `status: "current"` in the example **contradicts the policy**, even though the response is fresh to HTTP caches.

For fast-changing or transaction-sensitive data, an API may set `Cache-Control: no-store` or stricter caching rules. However, **disabling HTTP caching does not make the source system real-time**: replicas, ETL pipelines, and ledgers still have their own lag.

### 4.2. What Do `Age` and `ETag` Help With?

When a response passes through an HTTP cache, `Age` helps assess the cached response's age. Clients must still combine it with `asOf` or source timestamps to evaluate **business data age**.

`ETag` enables conditional requests:

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101 HTTP/1.1
Host: api.warehouse.example
If-None-Match: "snap-7842"
```

The origin may return `304 Not Modified` when the selected representation's validator still matches. That lets clients reuse the cached representation per HTTP rules, yet **does not prove real-world stock is still 12**; if the source hasn't updated, the same stale snapshot still validates as unchanged. Distinguish **representation unchanged** from **business data fresh enough**.

When a response body embeds `generatedAt` changing on every call, the origin must align its validator with the **actual representation**, never reusing a **strong ETag** across representations with differing bytes. If ETag is meant to identify a source snapshot, design representation/caching semantics accordingly or choose an appropriate validator mechanism. **ETag is not a substitute for `asOf`**, and its generation must be tested alongside the response schema.

### 4.3. Do Not Misuse HTTP Status Codes for “Partial Data”

`206 Partial Content` carries **HTTP range request** semantics and should not be misused to mean “only 8/10 warehouses responded” in an aggregated JSON payload. If an API permits partial results, design a **response schema with `completeness` and `missingSources`** and an appropriate status code per contract; if complete data is mandatory, return an appropriate error (e.g., `503 Service Unavailable` when a required dependency is down) instead of fabricating a number.

`202 Accepted` fits only when a request is **accepted for asynchronous processing** (e.g., triggering a snapshot refresh job). Never use `202` as a generic stand-in for “my returned data is stale”.

## 5. Provenance: Identifying the Authoritative Source and Lineage

**Provenance** describes where data originated, who owns it, and which transformations shaped it. In aggregated APIs, provenance matters because the same field name can be assembled from multiple sources.

```mermaid
flowchart LR
    A["Inventory ledger<br/>onHand, reserved, damaged"]
    B["Warehouse scanner<br/>physical count"]
    C["Availability service<br/>normalization + calculation"]
    D["Read replica / cache<br/>snapshot + lag"]
    E["Inventory API<br/>availableQuantity"]
    F["Commerce application"]
    A --> C
    B -. "Cycle count / reconciliation" .-> C
    C --> D
    D --> E
    E --> F
```

In this example:

- `inventory-ledger` can be the **authoritative source of truth** for inventory transactions.
- Warehouse scanners supply physical counts for reconciliation, not silently overriding the ledger.
- `availability-service` computes derived values using business formulas and policies.
- Replicas/caches can add lag before the API returns data.

**Naming a source does not prove it is trustworthy.** Providers must publish which data each source owns, which controls validate it, and when fallbacks trigger.

### 5.1. Source, Lineage, Snapshot, and Transformation Differ

| Metadata | Example | Why Is It Needed? |
| --- | --- | --- |
| `source.system` | `inventory-ledger` | Identifies the originating system. |
| `source.kind` | `authoritative`, `derived`, `external` | Clarifies source role per contract, not self-claimed security trust. |
| `source.recordId` | `ledger-item-4381` | Reconciles source records where permitted. |
| `source.snapshotId` | `snap-7842` | Pins the dataset used for the computation. |
| `source.version` | `revision-471` | Supports change ordering and investigating delayed data. |
| `transformation.id` | `inventory-availability-v2` | Identifies the applied calculation formula/policy. |
| `asOf` | `2026-11-27T09:00:00Z` | Clarifies snapshot/measurement timestamp. |
| `quality.validationStatus` | `passed` or `warning` | Signals which checks ran, without implying absolute truth. |

Not every public API should expose internal `recordId`s or pipeline topology: those can be sensitive, leak architecture, or create unwanted coupling. Expose **logical source codes**, **unguessable snapshot IDs**, method identifiers, and timestamps while keeping internal details in access-controlled logs/traces.

### 5.2. Multiple Sources Do Not Form One Single Snapshot

An aggregated response:

```json
{
  "sku": "SKU-101",
  "totalAvailable": 18,
  "warehouses": [
    {
      "warehouseId": "WH-HCM",
      "availableQuantity": 12,
      "asOf": "2026-11-27T09:00:00Z",
      "source": "inventory-ledger-hcm"
    },
    {
      "warehouseId": "WH-HN",
      "availableQuantity": 6,
      "asOf": "2026-11-27T08:40:00Z",
      "source": "inventory-ledger-hn"
    }
  ],
  "dataQuality": {
    "status": "stale",
    "completeness": "complete",
    "aggregatePolicy": "sum_of_latest_available_snapshots"
  }
}
```

`totalAvailable = 18` sums two numbers from **two different instants**, **not a globally consistent snapshot at 09:00Z**. If an app needs to allocate stock concurrently across both warehouses, this aggregation may be insufficient.

Never publish a single `generatedAt: 09:00:05Z` while hiding the two separate `asOf` timestamps. If an API provides a global watermark, explain its exact guarantee—e.g., **“all sources processed at least through T”**, plus late-event and retroactive-edit handling.

### 5.3. Source Labels Carry Value Only Across Trust Boundaries

If source selection arrives from a client via an `X-Source: trusted-ledger` header, **never treat that label as verified provenance**. The server must verify sources itself and generate metadata from trusted pipelines. For inter-organizational integrations, use event signatures, integrity checks, or audit trails per threat model; **standard ETags and checksums do not prove publisher identity**.

## 6. Designing Contracts for Current, Stale, and Missing Data

A key design decision is **whether the API may return stale data when a source fails**. Two typical modes exist:

- **Best effort:** returns the best available value **along with a `stale` flag and source timestamp**, for flows that tolerate older data.
- **Strict freshness:** refuses to present data as fresh once past threshold; returns a clear error code and remediation path, or initiates a refresh job.

### 6.1. Example Documented Freshness Query Parameter

```http
GET /v1/warehouses/WH-HCM/inventory/SKU-101?freshness=strict HTTP/1.1
Host: api.warehouse.example
Accept: application/json
Authorization: Bearer <access-token>
```

Under the example contract:

| `freshness` | Condition | Behavior |
| --- | --- | --- |
| `strict` | `asOf` within ≤ 30 seconds of server evaluation and source healthy | Return `200`, `dataQuality.status: "current"`; otherwise error, never serving stale data as current. |
| `best-effort` | Latest valid snapshot available | Return `200` with `current` or `stale`, including `asOf` and `reason` if stale. |
| Omitted | Published default, e.g., `best-effort` | Never silently change default on version upgrades without considering legacy consumers. |

Thresholds and modes must be **published with their intended use**, not treated as magic switches that force sources to become instant. A provider may define one global threshold, per-resource thresholds, or no `strict` mode; HTTP itself attaches no built-in meaning to a `freshness` query parameter.

### 6.2. When Strict Freshness Cannot Be Met

Illustrative response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 5

{
  "type": "https://api.warehouse.example/problems/inventory-too-old",
  "title": "Sufficiently fresh inventory data unavailable",
  "status": 503,
  "code": "FRESHNESS_REQUIREMENT_NOT_MET",
  "requiredMaxAgeSeconds": 30,
  "latestAvailableAsOf": "2026-11-27T08:40:00Z"
}
```

`503` is **one policy choice** when a required dependency is temporarily unable to satisfy the request, not an HTTP-mandated status for all stale data. Other APIs may pick different errors per service model; stay consistent and document it. `Retry-After: 5` is a hint and **does not guarantee fresh data will be available in 5 seconds**. `code` and age properties are Problem Details extensions in the example.

When an API cannot guarantee freshness, it must not pretend `200 current` just to avoid returning errors. Consumers need to know when to **block transactions, prompt users, or fall back to an authoritative stock-reservation workflow**.

### 6.3. Reading Inventory Is Not a Stock Reservation

This is a critical business limitation: even a fresh, accurate inventory read **does not guarantee** sufficient stock remains when creating a reservation afterward.

```mermaid
sequenceDiagram
    autonumber
    participant C as Commerce App
    participant I as Inventory Read API
    participant R as Reservation API
    C->>I: GET SKU-101 (freshness=strict)
    I-->>C: 200, available=12, asOf=09:00:00Z
    Note over C: Client displays in stock
    Note over I,R: Another order may change stock
    C->>R: POST reservation quantity=12
    R->>R: Check and reserve stock atomically
    alt Enough stock at execution time
        R-->>C: 201 Created
    else Insufficient stock
        R-->>C: 409 or business error per contract
    end
```

**Freshness does not equal a reservation guarantee.** Reservation flows must check stock and mutate state atomically at write time; never rely solely on a preceding `GET` response to prevent overselling.

## 7. Data Schemas: Required Fields and When `null` Is Permitted

To make the contract machine-readable, use OpenAPI 3.1/JSON Schema for minimal quality metadata. Example **single-warehouse response**, where the `current` threshold is further documented in prose and enforced in business logic:

```yaml
type: object
required: [sku, warehouseId, availableQuantity, unit, dataQuality]
properties:
  sku:
    type: string
    minLength: 1
  warehouseId:
    type: string
    minLength: 1
  availableQuantity:
    type: [integer, "null"]
    minimum: 0
    description: >
      Orderable unit count per warehouse formula.
      null only when source cannot provide a reliable value.
  unit:
    type: string
    const: each
  dataQuality:
    type: object
    required: [status, generatedAt, source]
    properties:
      status:
        type: string
        enum: [current, stale, unavailable, unknown]
      asOf:
        type: string
        format: date-time
      generatedAt:
        type: string
        format: date-time
      reason:
        type: string
      source:
        type: object
        required: [system]
        properties:
          system:
            type: string
          snapshotId:
            type: string
        additionalProperties: false
    additionalProperties: false
additionalProperties: false
```

This is a **shape schema**, insufficient alone for cross-field invariants. The contract must also define rules such as:

- `status = current` or `stale` → `availableQuantity` is an integer verified under policy, `asOf` required.
- `status = unavailable` → `availableQuantity = null`; `reason` describes the failure if safe to disclose.
- `status = unknown` → never claim freshness compliance despite having `generatedAt`.
- `asOf` must not lie in the future beyond allowed clock-skew tolerances.
- `source.system` uses managed logical codes, not arbitrary internal hostnames or IPs.
- If `status = current`, age measured from the published reference clock must **satisfy the threshold**.

Constraints can be partially encoded with JSON Schema `if/then` or `oneOf` where supported by tooling; nonetheless, clock-based freshness and source verification **must be enforced at runtime and tested in integration suites**.

### 7.1. Consistent Time Representation

For API timestamps, publish a consistent representation standard, such as RFC 3339 timestamps with explicit offsets:

```json
{
  "asOf": "2026-11-27T09:00:00Z",
  "generatedAt": "2026-11-27T16:00:05+07:00"
}
```

These two timestamps are **5 seconds** apart, not 7 hours. Clients must parse timezones/offsets properly before computing age. Never emit `"27/11/2026 09:00"` without a timezone or convention; never rely solely on unmanaged client clocks for freshness checks.

If timestamps are rounded to seconds, milliseconds, or microseconds, document the **actual resolution** and comparison rules. Never fabricate fractional digits without measurement backing.

### 7.2. Metadata in Body or Headers?

**Response-wide metadata** can live in headers per contract, yet no standard HTTP header expresses arbitrary business `source`/`asOf` semantics. In responses aggregating multiple sources, **per-field/per-item metadata in the JSON body** is usually clearer.

| Placement | When Suitable | Risks to Avoid |
| --- | --- | --- |
| Standard HTTP headers (`Date`, `ETag`, `Cache-Control`) | Protocol behavior, caching, validation | Misreading as “source data freshness”. |
| Custom application headers | Single response-wide metadata value, e.g., correlation ID | Proxies may strip; unsuitable for multi-source data; must be documented and secured. |
| `dataQuality` object in JSON | Per-item/per-field freshness, quality, and provenance | Larger schema; limit keys and avoid exposing internal architecture. |
| Separate metadata endpoint | Deep audit/lineage queries for authorized callers | Extra round-trip, risk of version drift between data and metadata. |

If metadata lives at a separate endpoint, support **snapshot ID or version** lookup so callers inspect provenance for the **exact version** of data they read.

## 8. Edge Cases in Aggregated and Synced Systems

### 8.1. Late-Arriving Sources or Retroactive Edits

Suppose a stock event occurred at `09:00Z` yet synced only at `09:10Z`. `ingestedAt` is `09:10Z`, while `eventOccurredAt` is `09:00Z`. Setting `asOf = ingestedAt` without explanation misleads consumers into thinking the figure reflects all events up through `09:10Z`.

Pipelines handling late events need **watermarks, retroactive correction rules, snapshot versioning**, and clear rules on whether `asOf` can advance or rewind. Financial data also distinguishes **business effective time** from **system recorded time**, sometimes requiring both.

### 8.2. Replica Lag and Failover

Read replicas can trail primary databases; failover can switch reads across replicas with differing lag. Sequential reads returning `snapshot 7842` and then `7839` make data appear to “go backward”.

The contract should choose:

- Accept eventual consistency with explicit version/as-of metadata and clear behavior.
- Provide **monotonic reads** or “read-your-writes” via sessions/versions if business logic requires it.
- Route critical decision reads to a stronger consistency source, accounting for latency and load costs.

Never assume monotonically increasing `generatedAt` implies newer source records. When comparing snapshots, **authoritative per-source sequences/versions** are more reliable than unsynchronized timestamps.

### 8.3. Partial Data

Aggregating stock across 10 warehouses when only 8 respond:

```json
{
  "sku": "SKU-101",
  "totalAvailableFromRespondingWarehouses": 42,
  "dataQuality": {
    "status": "partial",
    "respondingSources": 8,
    "expectedSources": 10,
    "missingSources": ["WH-DN", "WH-CT"],
    "generatedAt": "2026-11-27T09:00:05Z"
  }
}
```

This is an **illustrative aggregated schema** with status `partial`, distinct from the **single-warehouse** enum shown earlier. Never return `totalAvailable: 42` as if it covered all 10 warehouses. Naming the field `totalAvailableFromRespondingWarehouses` makes scope clear; if `missingSources` must stay hidden for security, at least expose a coverage/quality indicator so consumers know data is incomplete.

If publishing a `totalAvailable` field, explicitly define whether missing sources cause it to be **omitted, `null`, or returned as partial under another name**—never silently shift its meaning.

### 8.4. Fallbacks Can Change the Data Type

When the warehouse ledger is offline, a system might fall back to a forecast. Keeping `quantityType: "observed"` in the body is a **contract violation**. A proper fallback must state `quantityType: "estimated"` or use a distinct estimate structure, recording the actual **source** and **methodVersion** used.

Never return forecasted numbers under a field name promising “actual stock” if consumers use it to accept immediate orders.

### 8.5. Snapshot Consistency Across Paginated Queries

A multi-page aggregation API could serve page 1 from snapshot `v10` and page 2 from `v12`, causing duplicated or skipped items when data changes mid-pagination.

When consumers need a stable result set, issue a **snapshot/cursor token** pinned to a data version with a defined expiration. Protect tokens with access controls and avoid leaking internal data. Never publish `asOf` on page 1 and assume subsequent pages automatically share the same snapshot.

## 9. Provenance, Privacy, and Auditability

Provenance metadata aids reconciliation, yet can also leak sensitive details:

- Internal hostnames, database topology, replication layout, or undisclosed vendors.
- Employee identifiers who entered or edited records.
- Document codes, customer IDs, or locations outside the caller's permissions.
- Forecasting model internals and sensitive commercial data sources.

Therefore, **never expose full internal lineage by default**. A role-based design can expose logical `source.system` and `asOf` to regular clients while restricting detailed audit trails to authorized operations accounts.

**Never trust provenance metadata arriving in client requests** for authorization or accuracy claims. Generate source metadata inside trusted pipelines and store it with versions/snapshots; for cross-organization assurance, use signatures or protected audit logs per threat model. Avoid logging tokens or personal data purely for traceability.

## 10. Error Handling and Consumer Policies

### 10.1. When Can Stale Data Be Used?

| Consumer Task | Can Stale Data Be Used? | Illustrative Rule |
| --- | --- | --- |
| Displaying stock trends on dashboards | Yes, if showing `asOf` and warning | Never label as “live” when `status = stale`. |
| Highlighting low-stock products | Yes, within agreed tolerance | Note lag; never auto-block sales on uncertain sources. |
| Rendering an “Order” button | Depends on business and risk tolerance | May display provisionally, provided reservation re-verifies stock. |
| Executing stock hold / deduction | Never rely solely on stale GET | Use write operations enforcing atomic stock and consistency checks. |
| Financial reconciliation or final billing | Usually requires verified source/accuracy | Never use estimates unless explicitly permitted by contract. |
| Closed-period historical analytics | Yes, using pinned snapshots | Track version, effective time, and any retroactive adjustments. |

**Required freshness is a business requirement, not just a cache setting.** A dashboard can tolerate minutes of lag; a stock reservation must verify truth at execution time. Providers and consumers should agree on latency budgets and fallback plans when thresholds cannot be met.

### 10.2. Do Not Retry Infinitely to “Force Fresh Data”

If an API returns `503` because snapshots are too stale, rapid tight-loop retries increase load without reducing sync lag. Consumers should:

1. Inspect `code` in Problem Details and `Retry-After` if present.
2. Apply backoff/jitter and enforce an overall deadline.
3. Fall back to `best-effort` **only when the business flow permits**.
4. When stock confirmation is required, call a transactional operation endpoint rather than hammering `GET`.
5. Record a temporary undetermined state for users and operations.

### 10.3. Presenting Uncertainty in UIs

When receiving `status = stale` with `asOf = 08:40Z`, show “Inventory last updated at 08:40 UTC; may have changed” rather than “Exactly 12 in stock”. When data is unavailable, show “Unavailable” rather than “Out of stock”.

Clients must never treat `estimatedDelivery.expectedAt` as a legally binding deadline. UI presentation must reflect the published **data kind and certainty**.

## 11. Quality Monitoring and SLOs

A freshness commitment cannot be operated without measurement. Useful metrics include:

| Metric | Illustrative Operational Definition | Benefit |
| --- | --- | --- |
| **Data age** | `responseEvaluatedAt - asOf` per agreed clock source | Detects overly stale source data. |
| **Ingestion lag** | `ingestedAt - eventOccurredAt` where clocks align | Separates late arrival from slow processing. |
| **Processing lag** | `processedAt - ingestedAt` | Measures internal pipeline duration. |
| **Freshness compliance** | Share of `strict` requests meeting snapshot threshold | Tracks published SLOs. |
| **Completeness** | Valid responding sources/records vs. expected total | Detects partial data availability. |
| **Correction rate** | Share of values revised after reconciliation | Evaluates pipeline accuracy. |
| **Provenance coverage** | Share of responses carrying required source/version metadata | Catches untraceable responses. |
| **Stale fallback rate** | Share of responses serving stale data under policy | Signals abnormal fallback reliance. |

SLOs must specify **scope, measurement window, percentiles or ratios**—e.g., “99% of `strict` queries per month return snapshots with `dataAge ≤ 30s` when sources are healthy, excluding announced maintenance” (an example only, not a guarantee). When `strict` errors on stale snapshots, measure **freshness compliance across all `strict` requests** rather than sampling only `200` responses, which would distort metrics.

Never measure quality solely using API `generatedAt`, as that hides source lag.

## 12. Contract Testing Matrix

| ID | Condition | Expectation |
| --- | --- | --- |
| QUAL-01 | Source fresh enough, exact integer unit | `200` with `unit=each`, `status=current`, source `asOf`, valid provenance. |
| QUAL-02 | Snapshot 5 minutes old, API just built response | Fresh `generatedAt` yet `status=stale` per threshold; never masked as live. |
| QUAL-03 | Stale snapshot, `freshness=strict` request | Never returns stale count as `current`; documented error and code returned. |
| QUAL-04 | Stale snapshot, `best-effort` request | May return stale value with `stale`, `asOf`, and appropriate reason. |
| QUAL-05 | Source returns nothing | `availableQuantity=null` or error per contract; **never default to 0**. |
| QUAL-06 | Actual stock is 0 | Returns `0` with valid status, distinct from unknown. |
| QUAL-07 | Replica lag causes `asOf` to go backward | Provider enforces/documents consistency policy; client never uses `generatedAt` as monotonic version. |
| QUAL-08 | Two warehouses have different `asOf` | Per-warehouse metadata; aggregate never claims a single snapshot unless true. |
| QUAL-09 | 2 of 10 sources unresponsive | Accurate `completeness/coverage`; never label partial sum as full total. |
| QUAL-10 | HTTP cache serves response with `Age` | Client treats `Age` as cached response age, not source `asOf`. |
| QUAL-11 | `If-None-Match` matches, origin returns `304` | Accurate cache validation; never artificially advances source timestamp. |
| QUAL-12 | JSON money/weight has multiple decimals | Format, scale, rounding, and unit follow contract; no false precision. |
| QUAL-13 | Source value is a forecast rather than observation | Returns `kind=forecast` or appropriate schema; never labeled observed. |
| QUAL-14 | Future `asOf` from clock skew | Detected against tolerance; never blindly marked `current`. |
| QUAL-15 | `generatedAt` uses `+07:00`, `asOf` uses `Z` | Compares absolute instants accurately, never off by 7 hours. |
| QUAL-16 | Consumer receives new `dataQuality.status` | Never treats unfamiliar status as `current` for sensitive actions. |
| QUAL-17 | Tenant A caller probes tenant B lineage | No source record IDs or cross-tenant data leaked. |
| QUAL-18 | Snapshot ID points to old version while metadata looks new | Inconsistency detected; data not marked verified. |
| QUAL-19 | GET shows stock, concurrent client reserves it | Reservation re-validates stock at write time; no oversell from prior GET. |
| QUAL-20 | Pipeline drops event then corrects history | Clear version/as-of and correction policy allow consumer reconciliation. |

### 12.1. Sample Acceptance Criteria

```text
AC-FRESH-01
Given inventory-ledger snapshot has asOf = 09:00:00Z
And   provider evaluates at 09:00:20Z, current threshold = 30 seconds
When  client GETs inventory with freshness=strict
Then  response has status = current and exact snapshot asOf
And   availableQuantity follows contract unit and formula

AC-FRESH-02
Given snapshot has asOf = 08:40:00Z and provider evaluates at 09:00:00Z
When  client GETs inventory with freshness=strict
Then  stale figure is not returned as current
And   error with code FRESHNESS_REQUIREMENT_NOT_MET is returned per contract

AC-UNKNOWN-01
Given source system is offline with no valid snapshot
When  client GETs inventory under mode permitting unavailable representation
Then  availableQuantity = null, dataQuality.status = unavailable
And   does not return 0 or an estimated number disguised as observed
```

Test real side effects, logs/traces, timestamps, and snapshots in test environments rather than checking a few JSON fields. For multi-replica or event-driven architectures, add tests for races, late events, failovers, and clock skew.

## 13. Case Exercises and Answers

### Case 1 — API Returns a Very Recent `generatedAt`

The API returns `availableQuantity: 5`, `generatedAt = 09:00Z`, yet aggregates from a snapshot with `asOf = 08:30Z`.

**Answer:** The response was **just generated**, yet the **source data is 30 minutes old** at 09:00Z. Clients cannot use `generatedAt` to assume stock is fresh. The provider must expose `asOf` and set the proper freshness status.

### Case 2 — Sensor Reports `27.123456 kg`

The scale only measures accurately to `0.1 kg`, yet the API returns six decimal places.

**Answer:** That is **false precision**. Contracts must specify resolution, error margins, and rounding—never infer accuracy from digit count.

### Case 3 — Warehouse Timeout, API Returns `0`

The API converts `source_timeout` into `availableQuantity: 0` so the frontend avoids seeing `null`.

**Answer:** Corrupts the semantic distinction between **“out of stock”** and **“stock unknown”**. Return `null`/`unavailable` or an error per contract so consumers decide safely.

### Case 4 — HTTP Cache Reports Response Still Fresh

Response carries `Cache-Control: max-age=60` and `Age: 10`, yet source `asOf` is 20 minutes old.

**Answer:** HTTP cache freshness **differs** from data freshness. Caches may reuse the response under HTTP rules, while consumers must inspect source timestamps for business decisions.

### Case 5 — 8 of 10 Warehouses Responded

The API sums the 8 responding warehouses under `totalAvailable` without reporting missing warehouses.

**Answer:** Scope and completeness mismatch. Return coverage metadata, rename to reflect “sum of responding sources”, or reject if the contract mandates all 10 warehouses.

### Case 6 — Provenance Claims `"trusted"`

The API returns `source: "trusted"` without IDs, versions, or verification processes.

**Answer:** A self-declared `"trusted"` label proves neither provenance nor accuracy. Use controlled logical source codes, snapshots/versions, transformation rules, and authorized audit trails.

### Case 7 — Client Reads 12, Then Reserves 12

GET returns 12 from a fresh snapshot, yet another client immediately reserves 4 units.

**Answer:** GET does not lock resources; reservations must check and hold stock atomically per contract. Freshness does not guarantee the outcome of subsequent writes.

### Case 8 — `status=stale` Yet UI Shows “12 Left”

The frontend ignores `dataQuality` once it parses the number.

**Answer:** The consumer dropped critical semantics. Render the `asOf` time/warning and restrict inappropriate actions; never treat a syntactically valid number as a live guarantee.

## 14. Pre-Release API Checklist

1. **Field definitions**: do `availableQuantity`, `amount`, `estimatedAt`, or `score` clearly define meaning, unit, range, `null`/defaults, and formulas?
2. **Accuracy and resolution**: does documentation distinguish observed values, estimates, uncertainty intervals, precision, rounding, and verification methods?
3. **Timestamps**: does each `asOf`/`observedAt`/`ingestedAt`/`generatedAt` document its origin clock, timezone, and skew rules?
4. **Freshness policy**: are thresholds, evaluation rules, `strict`/`best-effort` modes, and slow-source errors defined?
5. **Provenance**: can source of truth, logical source code, snapshot/version, and transformations be traced within access limits?
6. **Multiple sources**: do aggregates reflect per-source timestamps, watermarks, completeness, lag, and fallbacks?
7. **HTTP metadata**: are `Date`, `Age`, `Cache-Control`, and `ETag` clearly separated from **business data freshness**?
8. **Edge cases**: are `0`/`null`/unknown, stale, partial, clock skew, late events, failover, empty results, and backward snapshots handled explicitly?
9. **Consumer decisions**: which data is display-only, which allows automation, and when must transactional verification be called?
10. **Security and performance**: does provenance avoid leaking infrastructure/PII, and does metadata stay compact without adding excessive overhead?
11. **Compatibility**: is there a consumer upgrade plan when adding quality fields, changing enums, formulas, or freshness thresholds?
12. **Testing and operations**: are source outages, timeouts, retries, lag, data quality, SLOs, and snapshot reconciliations tested?

## Takeaways

**Accuracy** answers whether data has the right meaning, right unit, trustworthiness, and uncertainty bounds. **Freshness** answers up to what instant data reflects reality, not merely when the API generated the response. **Provenance** answers where data originated, who owns it, and what transformations it passed through.

A reliable integration API does more than return `200` with type-valid fields; it tells consumers **which decisions that data safely supports**, when they must re-verify, and how to handle stale, partial, or unavailable data. When those boundaries are documented in schemas, metadata, error policies, and test criteria, providers and consumers coordinate safely, measure quality, and evolve without turning a “plausible-looking number” into a business failure.
