# Distinguishing Contract Version, Deployment Version, and Data Version

An application calls **GET /v1/orders/ord_901**. The server returns a response conforming to API v1, even though the running code is release **2026.11.27.3**, the database has gone through **migration 42**, and the order record itself carries **version = 17**. These four numbers appear together **without contradicting each other**: they answer different questions.

Confusing API contract version, deployment version, and data version leads to dangerous decisions. A team may bump a build yet accidentally alter responses and break clients; another team bumps the URL from **/v1** to **/v2** merely because a database column changed; or operations rolls code back to an older build after a migration even though that build no longer understands the new data.

In the chapter **Contract Evolution, Versioning, and Compatibility**, belonging to the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**. This lesson helps separate version axes, identify which changes impact clients, design safe deployments, and protect compatibility when APIs, source code, and data evolve at different cadences.

## 1. Three questions, three types of versions

| Version type | Primary question | Example | Who cares? |
| --- | --- | --- | --- |
| **Contract/API version** | Which **shape, semantics, and behavior** are caller and provider committed to communicating with? | **/v1/orders**, **/v2/orders**, a versioned media type | Integrating clients, API teams, contract testers |
| **Implementation/deployment version** | Which **build of code or configuration** is actually handling requests on an environment/instance? | **release-2026.11.27.3**, image digest, Git commit | Dev teams, DevOps, SREs, incident responders |
| **Data version** | Which **storage model, message format, or data state** generation is active? | **DB schema migration 42**, event schema v3, order revision 17 | Databases, services, event consumers, concurrency control, and migrations |

The phrase **data version** can refer to several different things: **data structure version** (*schema version*), **event/file format version**, **record state version** (*revision/version token*), or a **snapshot** at a point in time. Never collapse all of them into one ambiguous field named **version** and use it to govern API compatibility.

### 1.1. Real-world example containing all three axes

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Hypothetical response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_901-r17"
Cache-Control: private, no-cache

{
  "id": "ord_901",
  "status": "confirmed",
  "total_amount": 500000,
  "currency": "VND"
}
~~~

Behind the scenes:

~~~text
API contract:       Order API v1
Running build:      checkout-service release-2026.11.27.3
Database schema:    migration 42
Order row revision: 17
Event payload:      order.confirmed schema v2
~~~

**/v1** tells the caller it is using API contract v1 under this example system's design. **release-2026.11.27.3** identifies the deployed build. **migration 42** pertains to database structure. **revision 17** represents one state of the order for concurrency control, while **event schema v2** is the data contract on the event channel. They **do not need matching numbers or synchronized increment schedules**.

In the response, **ETag** is an HTTP validator for the selected representation, managed by the server. The string **"order-ord_901-r17"** merely illustrates how a server might construct an ETag; **ETag does not have to equal the database row version** and clients must never construct it themselves by guessing patterns. If the server changes representations across v1/v2, encoding, or other dimensions, validator rules must also obey HTTP semantics.

### 1.2. Relationship diagram

~~~mermaid
flowchart LR
    C1[Old client: API v1] --> G[API gateway or router]
    C2[New client: API v2] --> G
    G --> A[Order Service: build R38]
    A --> D[(Database schema 42)]
    D --> R[Order revision 17]
    A --> E[Event schema v2]
    E --> W[Consumer build R19]
~~~

One build can serve **multiple API versions**, one database schema can serve **multiple builds during a rolling deployment**, and a v2 event can be read by a consumer running a completely different software version. Hence, a more accurate model of relationships is:

~~~text
Contract version --supported by--> Running implementation
Running implementation --compatible with--> Data schemas/formats
Data revision --represents--> State of a specific resource
~~~

These are **compatibility relationships**, not a one-to-one mapping.

## 2. Contract version: what callers are allowed to expect

An **API contract** is the set of commitments callers can rely on. Beyond URLs and field names, it includes:

- Methods, URIs, query/path/header parameters, and data types.
- Request/response media types, required/optional fields, enums, and meanings of null and omitted fields.
- Business semantics: what a "confirmed" order means; when cancellation is allowed; how totals are calculated.
- HTTP codes, error structures, idempotency, concurrency preconditions, and pagination.
- Authentication, authorization, tenant scopes, and changes that can affect callability.
- Observable commitments on ordering, freshness, limits, timeouts, and webhooks when included in the contract.

Changing a URL label while keeping these commitments unchanged **does not itself create a need for a new version**. Conversely, changing conditions clients depend on **can be a breaking change even when URLs and JSON schemas look unchanged**.

### 2.1. Example change that does not necessarily need /v2

Initial API v1:

~~~json
{
  "id": "ord_901",
  "status": "pending"
}
~~~

Later, the server may add an optional field:

~~~json
{
  "id": "ord_901",
  "status": "pending",
  "estimated_delivery_at": "2026-12-01T10:00:00Z"
}
~~~

Adding a response field **can be backward compatible** if the v1 contract specifies that clients must ignore unknown response fields, meanings of existing fields stay intact, and actual clients do not enforce closed schemas. Yet if clients use parsers rejecting *additional properties*, this change can cause errors. Therefore, "adding a field is always safe" is an oversimplification: examine **the published contract and existing client behavior**.

### 2.2. Changes commonly considered contract-breaking

| Change | Risk to callers using old contract |
| --- | --- |
| Remove or rename a published field | Clients fail to parse or lose required data |
| Change a response field from string to number | Decoders, code, or UI can break |
| Turn a previously optional request field into required | Old requests get rejected |
| Change the meaning of an existing value | Clients make wrong business decisions despite successful parsing |
| Narrow validation rules old clients rely on | Previously allowed operations now fail |
| Change status/error contract or retry semantics | Caller recovery logic may break |
| Change committed cursor/sort/consistency rules | Paginated sync may skip or duplicate data |
| Change scopes/permissions causing clients to lose access | Integrations disrupt; needs transition plan |
| Make incompatible changes to event or webhook format/meaning | Consumers drop events or apply wrong updates |
| Add an enum value in a closed-value contract | Clients may fail to handle the new state |

A change can **preserve the schema** yet **break semantics**. For example, an API keeps **price** as a number yet changes it from "VND" to "thousands of VND" without updating the field or published unit. Clients still parse it yet may charge wrong amounts. This is a severe kind of change.

### 2.3. SemVer can be used, yet no universal HTTP rule enforces it

A team may manage API docs or packages with **MAJOR.MINOR.PATCH**, bumping major on breaking changes, minor on compatible additions, and patch on contract-preserving fixes. However:

- **SemVer is not an automatic rule of every HTTP API.**
- URL **/v1** does not need to change on every internal minor/patch bump.
- Clients need to know **the exact contract and compatibility policy**, not just see a number increment.
- Fixing a server bug can **change behavior clients relied on**, so impact still needs assessment.

APIs can also version via paths, queries/headers, or media types. That choice is a protocol and governance decision, distinct from build or database versions.

## 3. Deployment version: the running software build

**Implementation/deployment version** identifies the specific artifact or code/config bundle serving requests: Git SHA, container digest, build number, release tag, or deployment ID. It serves **debugging, rollouts, auditing, incident observation, rollbacks, and internal compatibility tracking**.

Example sequence of releases:

| Running release | Supported API contracts | Internal change |
| --- | --- | --- |
| R35 | v1 | Initial unoptimized order handler |
| R36 | v1 | Added DB index, lower p95 latency, unchanged response |
| R37 | v1 | Fixed Payment Service retries and added telemetry |
| R38 | v1 and v2 | Added v2 adapter while keeping v1 |
| R39 | v1 and v2 | Swapped cache implementation, preserved contracts |

**Never bump API /v1 to /v2 merely because R36, R37, or R39 shipped** when committed observable behavior stays compatible. Conversely, a release can deploy a new v2 contract without forcing all old clients to upgrade immediately.

### 3.1. Multiple build versions can run simultaneously

During a rolling deployment or canary release:

~~~text
Region A: R37 (serves API v1)
Region B: R38 (serves API v1 and v2)
Canary 5%: R39 (serves API v1 and v2)
~~~

The same **/v1/orders/ord_901** request may be handled by R37 or R38 depending on routing. If one build returns a different field or handles an enum differently, clients experience **inconsistent errors per request**. Hence the critical rule:

> Every build serving traffic for **the same contract version** must uphold that version's commitments, barring explicitly published and controlled differences.

Never rely on a canary being "only 5%" to let v1 responses break compatibility on 5% of requests. Canary limits blast radius; **it does not turn a breaking change into a compatible one**.

### 3.2. Build versions do not need to appear in API responses

A system might attach a **request_id**, region, or operational metadata, yet is not required—and often should not—expose detailed build fingerprints to external clients. Providers can attach deployment IDs in internal telemetry to trace bugs while callers rely strictly on the API contract.

If a diagnostic version endpoint exists, avoid exposing details that aid vulnerability reconnaissance and enforce proper authorization. **Build numbers are not negotiation interfaces for callers**: clients should never pick JSON parsers based on whether today's request happened to hit pod R38 or R39.

### 3.3. Feature flags and configuration are also deployment state

Two instances running the same container image behave differently if feature flags or configs differ. In production, reproducing an incident by "release version" may require:

~~~text
artifact digest + config revision + feature flag snapshot
~~~

That does not mean exposing all those details in the API. What matters is **tracking enough context to explain differences**, and never toggling flags that alter the v1 contract for clients unless they were notified and prepared.

## 4. Data version: ask "which data?"

**Data version** is not one single concept. At least four kinds must be separated, because each solves a different problem:

| Concept | Example | Purpose | Does not represent |
| --- | --- | --- | --- |
| **Database schema version** | migration 42 | Tracks table, index, constraint, and migration state | Client-facing API contract version |
| **Record/entity revision** | order.version = 17 | Identifies state generation of one record, often for concurrency | Schema version or build version |
| **Data format/schema version** | stored document schema v3, event schema v2 | Decodes and transforms payloads/files/messages | Number of times a record mutated |
| **Snapshot/checkpoint version** | snapshot ID, sequence 10880, as_of timestamp | Identifies data observation point or sync position | URL version or running code version |

One table can sit at schema migration 42 while rows inside have revisions 3, 17, and 240. Those rows need not share revisions. Meanwhile, a JSON column may hold schema v2 and v3 documents during migration. Therefore, saying "data version is 3" is ambiguous without naming the system, dataset, and purpose.

### 4.1. Database schema version: generation of storage structure

Initial database example:

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    total_amount BIGINT NOT NULL
);
~~~

A later migration adds currency:

~~~sql
ALTER TABLE orders
ADD COLUMN currency CHAR(3);
~~~

Suppose the system records this change as **migration 42**. This is an **internal** schema version. It tells deployment teams which databases received the migration, what step runs next, and whether rollback is safe.

**No need to change /v1 to /v2 just because a currency column was added.** If API v1 already returned **total_amount** in fixed VND units, the new service can read currency and still build v1 responses as promised. On API v2, the service can publish currency per the v2 schema. These are **two distinct contract views over the same stored data**.

Conversely, if a migration shifts storage from **đồng** to **cents** or multiple currencies, the service must convert data and preserve each API version's semantics. Changing storage representation never justifies silently changing the meaning of **total_amount** that v1 clients rely on.

### 4.2. Record revision: state of a specific resource

Suppose `order.version = 17`, meaning the record currently has revision 17 under system rules. Two clients read it concurrently and both send PATCH. Without concurrency control, one client's update can overwrite the other's.

Example API with **ETag** for the same resource:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_901-r17"

{
  "id": "ord_901",
  "status": "draft",
  "shipping_note": "Deliver during business hours"
}
~~~

Client sends a conditional request:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
If-Match: "order-ord_901-r17"
Content-Type: application/merge-patch+json

{
  "shipping_note": "Deliver after 5 PM"
}
~~~

The server checks **If-Match** against the **current representation of the target resource** per HTTP preconditions, then runs authorization, business rules, and the controlled update. If the validator no longer matches, **412 Precondition Failed** is appropriate. For application state conflicts not expressed as HTTP preconditions, **409 Conflict** may fit per contract.

Note: **If-Match uses strong ETag comparison per HTTP semantics.** Do not treat weak ETags as equivalent substitutes for write conditions requiring strong comparison. ETags must be issued by the server for the representation; if database revisions feed into ETag generation, the server must still ensure the validator reflects meaningful changes to the compared representation.

### 4.3. Data schema version: format of stored or exchanged payloads

Suppose a service stores a JSON document in the database:

~~~json
{
  "schema_version": 2,
  "order_id": "ord_901",
  "amount_minor_units": 500000,
  "currency": "VND"
}
~~~

A newer version changes the internal structure:

~~~json
{
  "schema_version": 3,
  "order_id": "ord_901",
  "money": {
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

While both v2 and v3 exist in the same store during transition, the service must **read by `schema_version`**, normalize into the domain model, and emit API responses matching **the contract version chosen by the caller**. Never send raw internal v3 documents directly to API v1 clients if v1 never published that format.

### 4.4. Event schema version can simultaneously be another contract

An event published through a broker might look like:

~~~json
{
  "event_id": "evt_901",
  "event_type": "order.confirmed",
  "schema_version": 2,
  "occurred_at": "2026-11-27T08:02:00Z",
  "data": {
    "order_id": "ord_901",
    "total": {
      "amount": 500000,
      "currency": "VND"
    }
  }
}
~~~

**Important nuance:** Event schema version is a **data format version** of the message, yet when consumers depend on it, it is also the **contract version of the event interface**. It is not synonymous with **HTTP Order API v2**, even if both happen to use the number 2. Assess compatibility and version contracts for **each communication channel**: HTTP, webhooks, message brokers, and file exports.

When systems retain events long-term (event stores), format versions also affect **historical replay**. A new consumer understanding only schema v3 will fail when replaying v1/v2 events; you need adapters/upcasters or backward-compatible handling for old data.

### 4.5. Snapshot version and data point-in-time

A list response may include:

~~~json
{
  "data": [
    {"id": "ord_901", "status": "confirmed"}
  ],
  "meta": {
    "snapshot_id": "snap_10880",
    "as_of": "2026-11-27T08:05:00Z",
    "next_cursor": "opaque-cursor"
  }
}
~~~

Here **snapshot_id** or **as_of** describes a point-in-time observation of data. They help keep pagination stable or indicate freshness of reporting/search indexes. **They do not identify the running build**, nor do they represent **HTTP contract v1/v2**. Even if a cursor encodes a snapshot, clients should treat cursors as opaque and obey contract lifetimes/conditions.

## 5. One release, multiple contracts, and multiple data schemas is normal

Consider an illustrative deployment timeline:

| Time | Running build | HTTP contracts | DB schema | Data that may exist |
| --- | --- | --- | --- | --- |
| T0 | R35 | v1 | S40 | Rows in S40 structure |
| T1 | R36 | v1 | S41 | Old data with new nullable columns |
| T2 | R37 | v1 | S42 | Partially backfilled data, partially unbackfilled |
| T3 | R38 | v1, v2 | S42 | Same DB serving two API representations |
| T4 | R39 and R38 running together | v1, v2 | S42 | Multiple order revisions, event schemas v1/v2 per contract |
| T5 | R40 | v2; v1 via adapter if committed | S43 | Data normalized to new schema |

**S40–S43 are hypothetical schema labels** and R35–R40 are hypothetical release names, not mandatory conventions. The table shows **acceptable states when compatibility-tested**, not a guarantee that running migrations or releases in numeric order is automatically safe.

### 5.1. Compatibility matrix between builds and databases

A deployment team should maintain a table such as:

| Build | S40 | S41 | S42 | S43 |
| --- | --- | --- | --- | --- |
| R35 | Supported | Needs testing | Unsupported | Unsupported |
| R36 | Supported | Supported | Supported if old columns remain | Unsupported |
| R38 | Unsupported | Supported | Supported | Needs testing |
| R40 | Unsupported | Unsupported | Supported | Supported |

These cells only illustrate **why a compatibility matrix is needed**; they do not assert those specific builds exist. Make explicit:

- Which builds can **read** which data/schemas.
- Which builds **write formats** that other builds can read.
- Whether a **feature flag** or **backfill** is required before enabling features.
- Which builds are safe **rollback** targets after each migration.
- Whether old and new builds can **share the database concurrently** during rolling deployments.

**Read compatibility is not enough:** R35 might parse a new column yet overwrite records in the old format, wiping out fields R38 needs. Verify **both read and write compatibility under mixed-version configurations**.

### 5.2. There is no "API v2 = DB v2 = build v2" mapping

Aligning all three axes to the same number looks simple yet creates false coupling:

~~~text
API v1 -> Builds R35, R36, R37, R38...
API v2 -> Builds R38, R39, R40...
DB S42 -> serves Builds R37, R38, R39, R40 if compatible
Order revision 17 -> just one state of ord_901
~~~

A client calling API v1 does not need to know the database is on S42. Changing the database while keeping API v1 accurate does not force clients to upgrade. Deploying a security patch does not require changing all API paths. And when an order's revision increments from 17 to 18, **the API contract and build stay completely unchanged**.

## 6. Decouple DTO/API contracts from domain models and storage entities

A common architectural flaw is using **a single object class** as database entity, JSON response, and update request. Adding a DB column serializes straight out into the API unreviewed. Renaming a DB field suddenly breaks live clients' response parsing.

A layered design:

~~~mermaid
flowchart LR
    Q[HTTP client: v1 or v2] --> C[Contract adapter: request/response DTO]
    C --> V[Validation and authorization]
    V --> M[Domain model and business rules]
    M --> P[Persistence adapter]
    P --> D[(Current DB schema)]
    M --> O[Event adapter / outbox]
    O --> E[Separate event schema version]
~~~

A change in the **persistence adapter** does not automatically alter **response DTOs**. A change in **contract adapter v2** does not force the **domain model** to adopt v2 field names, nor force removing v1.

### 6.1. TypeScript example: two contracts, one model

Suppose the internal model uses explicit currency units:

~~~typescript
type Money = {
  amountMinorUnits: number;
  currency: "VND" | "USD";
};

type Order = {
  id: string;
  status: "pending" | "confirmed" | "cancelled";
  total: Money;
  revision: number;
};

// Contract v1 published total_amount as whole VND.
type OrderV1 = {
  id: string;
  status: string;
  total_amount: number;
};

// Contract v2 represents currency explicitly.
type OrderV2 = {
  id: string;
  status: string;
  total: {
    amount_minor_units: number;
    currency: string;
  };
};

function toOrderV1(order: Order): OrderV1 {
  if (order.total.currency !== "VND") {
    // Contract v1 cannot represent non-VND currencies.
    // Never silently return USD numbers as VND values.
    throw new Error("ORDER_NOT_REPRESENTABLE_IN_V1");
  }
  return {
    id: order.id,
    status: order.status,
    total_amount: order.total.amountMinorUnits
  };
}

function toOrderV2(order: Order): OrderV2 {
  return {
    id: order.id,
    status: order.status,
    total: {
      amount_minor_units: order.total.amountMinorUnits,
      currency: order.total.currency
    }
  };
}
~~~

This example assumes **v1 `total_amount` is always VND in the contract's minor unit**, which for VND in this illustrative convention is whole đồng. This is not a currency converter; **never coerce a USD order into VND merely by renaming fields**.

Key takeaways:

1. **One Order domain model** can produce **two different response contracts**.
2. **Never serialize database entities directly** if they hold server-owned fields or differ from the contract.
3. When v2 introduces capabilities v1 cannot represent, the server needs an **explicit policy**: restrict the feature for v1 clients, reject unrepresentable cases, or provide a controlled migration path.
4. Response adapters alone are insufficient: differing **request validators, error contracts, webhooks, and side effects** must also be assessed.

### 6.2. Avoid turning API v1 into disguised v2

Do not update `/v1/orders` to silently return:

~~~json
{
  "id": "ord_901",
  "status": "confirmed",
  "total": {
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

if v1 published **total_amount** and clients require it. The v2 response belongs on **/v2/orders**; changing v1 like this breaks un-upgraded clients.

To coexist, maintain separate v1/v2 routers/controllers/serializers sharing a domain service, or use a published representation selector. What matters is not class count, but **preserving every version's commitments throughout deployment**.

## 7. When is a new API contract needed?

A practical decision splits changes into at least three categories:

| Change category | Example | Handling approach |
| --- | --- | --- |
| **Internal only** | Query optimization, framework upgrade, adding index, service refactor | Keep contract if observable behavior stays compatible; bump build/deployment version |
| **Interface-compatible** | Adding optional response field in open schema, adding new endpoint | Can stay on v1 if policy and real clients permit; test and publish |
| **Compatibility-breaking** | Removing required field, changing type/unit, changing semantics, incompatible input tightening | May need new contract version, migration/adapter, or deprecation timeline |

Breaking changes cannot be determined solely by diffing OpenAPI JSON. A contract diff catches **fields/types/required/statuses**, yet misses whether **enum meanings, currency units, retry rules, data freshness, or access permissions** changed.

### 7.1. Adding response fields: compatibility conditions

Additions can stay on v1 if:

- Existing fields, types, requiredness, and meanings stay unchanged.
- Clients are required to **ignore unknown response fields**, with evidence most callers comply.
- Private or server-owned data is not leaked accidentally.
- Payload growth stays within limits committed to clients.
- ETags/cache keys/serialization do not change in ways breaking the published contract.

**Never add a sensitive field merely because "the schema is additive".** Every new field still needs authorization and privacy review.

### 7.2. Adding enum values: safe when the value set is designed open

Suppose `status` changes from:

~~~text
pending | confirmed | cancelled
~~~

to:

~~~text
pending | awaiting_manual_review | confirmed | cancelled
~~~

Old clients may not recognize **awaiting_manual_review**. If clients parse enums as closed sets and throw exceptions, the new API breaks integrations. If the contract allowed extensible values from the start and clients implement safe unknown fallbacks, adding states is more compatible.

However, **fallbacks must never interpret unknown as confirmed or paid**. For monetary or permission states, the safe reaction is usually **indeterminate/pending verification**, never auto-completing.

### 7.3. Adding security requirements is not simply "non-breaking"

Requiring **If-Match** on PATCH, requiring a new scope, or disabling old signing algorithms strengthens security, yet can break old callers. Balance **security needs** with **transition paths and communication**.

For severe vulnerabilities, providers may need emergency action despite breaking compatibility; communicate impact scope, recovery paths, and appropriate contract exceptions. Compatibility is **never a reason to retain insecure behavior indefinitely**.

## 8. Expand–migrate–contract: upgrading schemas without cutting off clients

To evolve database schemas with multiple live instances and clients, a common technique is **expand–migrate–contract**. The idea is staging storage changes through intermediate steps usable by both old and new code.

Suppose the `orders` table previously had:

~~~sql
-- Column used by old code.
total_amount BIGINT NOT NULL
~~~

You want to move to **amount_minor_units** and **currency** to support multiple currencies.

### Phase A — Expand: extend without removing the old path

Add new columns compatibly with the running build:

~~~sql
ALTER TABLE orders
ADD COLUMN amount_minor_units BIGINT;

ALTER TABLE orders
ADD COLUMN currency CHAR(3);
~~~

At this point, do not immediately enforce NOT NULL on new columns before historical rows are backfilled or old code writes them. Old code keeps writing **total_amount**; new code temporarily tolerates rows lacking the new columns.

**Database migration is its own deployment step**, requiring attention to table locks, scan costs, online DDL capabilities, and specific DBMS limits. Not every `ALTER` statement in every database runs instantaneously or lock-free.

### Phase B — Migrate: move data and code into transition state

Options include:

- **Backfill** historical rows to new values in checkpointed, reconciled batches.
- **Controlled dual-write:** code updates both old and new columns consistently inside appropriate transactions while old builds still run.
- **Read fallback:** if new columns are null, read from the old column and convert units accurately.
- **Track unmigrated row counts** and inspect data variants created by concurrent builds.
- **Protect correctness:** `total_amount` in VND cannot be mechanically assigned an arbitrary currency if old semantics lacked multi-currency support.

During this phase, old and new builds share the DB. If the new build creates **USD** orders that the old build cannot understand, **do not enable USD creation** until unsupported readers/writers are gone or safely isolated. This shows why **schema readiness does not mean all running implementations are ready**.

### Phase C — Contract: remove old parts when safe

Only after:

1. All running builds **no longer depend on the old column**.
2. Backfill is complete and key constraints are reconciled.
3. All workers, jobs, and scripts on deployment paths are managed, and relevant consumers upgraded or adapted.
4. Rollback plans no longer require the old path, or a safe roll-forward plan exists.
5. Monitoring confirms zero reads/writes still touch the old column.

...should you consider **dropping** the old column, enforcing new constraints, and cleaning up compatibility code. **Dropping an old DB column does not force retiring API v1** if the service can still serialize v1 accurately from the new data. Conversely, retiring API v1 is a separate **contract lifecycle** decision requiring deprecation planning and client coordination.

### 8.1. Reference rollout sequence

~~~mermaid
flowchart TD
    A[Schema S40 + Build R35 + API v1] --> B[Expand schema: S41]
    B --> C[Deploy build compatible with S40/S41]
    C --> D[Backfill + dual-read + controlled dual-write]
    D --> E[Deploy full fleet understanding new format]
    E --> F[Enable new features and API v2 if needed]
    F --> G[Monitor clients and data, complete transition]
    G --> H[Contract schema: drop old columns once unreferenced]
~~~

This is a common orchestration flow, not a rigid order. A specific migration may deploy code before schema steps or split steps further to minimize locking. What is mandatory is **verifying version coexistence at each step and having a recovery path before advancing**.

### 8.2. Dual-write risks

Writing simultaneously to two columns or two stores can cause data divergence:

~~~text
WRITE old.total_amount = 500000        -> succeeds
WRITE new.money.amount = 500000        -> fails
~~~

When both fields live in one database, wrap them in one transaction and enforce constraints. When data spans **two independent databases or services**, "dual-write" may require outbox, workflows, or reconciliation; never assume two HTTP writes are atomic. During transition, define the **source of truth** and drift-detection tooling.

## 9. Rolling deployments, canaries, and rollback capability

Safe API evolution is more than "run migration first, then deploy code". Describe system behavior **when part of the fleet is upgraded and the rest is not**.

### 9.1. Intermediate steps must be self-consistent

Suppose three instances run:

~~~text
Pod A: build R37
Pod B: build R37
Pod C: build R38 (canary)
Database: S42
~~~

R37 and R38 may concurrently:

- Read the same record.
- Update the same order or its revision.
- Emit events under different schema versions.
- Return **API v1** responses to the same client.

Therefore verify:

1. Do R37 and R38 share identical understanding of **statuses**, **currencies**, and business rules?
2. Does R38 write fields/schemas that R37 cannot read?
3. Do old consumers handle events emitted by R38 properly?
4. Do both builds produce valid, consistent **ETag/version tokens** for the same resource?
5. If an initial request hits R38 and a retry hits R37, do both understand the same **Idempotency-Key**, task state, and error contract?
6. Are caches or API gateways mixing v1/v2 variants?

**A successful canary** must verify **contract and data correctness**, not just CPU and latency. A new build that runs faster yet returns a payment status with altered meaning is still a failure.

### 9.2. Code rollback and data rollback are separate decisions

An operator can roll back from R38 to R37 in minutes, yet **database schema S42 and data written with new semantics remain**. For instance, R38 created records in **USD**, while R37 understands only **VND**. Even though binary R37 boots cleanly, it may mishandle the new data.

| Action | Can it be fast? | Issues to evaluate |
| --- | --- | --- |
| **Application rollback** | Yes if old artifact is available | Does old build understand current schema and data? |
| **Disable feature flag** | Yes | Newly written data persists; are workers/events still running? |
| **Roll back add-column migration** | Possible yet rarely needed | Dropping column after new writes loses data |
| **Roll back drop-column migration** | Hard or impossible via simple code | Old data may already be gone |
| **Restore DB backup** | Dedicated procedure, system-wide impact | Loses recent transactions; from which point to restore and reconcile? |
| **Roll forward** | Deploy fixed build on new schema | Must test and contain already-occurred side effects |

Therefore, a sound path is **expanding the schema first**, keeping old build read/write paths intact, enabling new-only features afterward, and cleaning up old columns last. Once irreversible data changes occur, recovery plans may need to favor **roll forward** over binary rollback.

### 9.3. Backfilling data does not immediately change the contract

Backfills can run for hours or days. Meanwhile, some rows have the new columns and others do not. The service must handle **intermediate states** without returning wrong v1 data or random 500s.

For example:

~~~text
Record A: total_amount=500000, amount_minor_units=500000, currency=VND
Record B: total_amount=750000, amount_minor_units=NULL, currency=NULL
~~~

During transition, adapters can use a controlled fallback for Record B. Enforce new constraints only after all rows reconcile and all writers switch to the new format. **Never guess currency without a trusted source**: for legacy rows governed by an explicit VND contract, apply the VND migration rule; for rows lacking info, handle exceptions rather than inventing wrong semantics.

### 9.4. Track migrations by state, not sequence number alone

**Schema migration version = 42** may mean only that DDL ran, not that backfill finished, data was verified, or every worker uses the new schema. Track additional indicators:

~~~text
schema_migration: 42 applied
backfill_completed_rows: 1,248,000
backfill_remaining_rows: 3,500
dual_write_mismatches: 0 observed
old_field_readers: still present
new_feature_enabled: false
~~~

These figures are illustrative. Operations should track separate states for **schema applied**, **backfill**, **code rollout**, **data validation**, **feature activation**, and **old-path removal**; one migration integer does not capture the whole progression.

## 10. Where is the API contract version selected?

Contract versions can be chosen in several ways. No single mechanism is mandatory for every API.

### 10.1. Version in path

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
~~~

~~~http
GET /v2/orders/ord_901 HTTP/1.1
Host: api.example.test
~~~

**Pros:** easy to see in logs, routing/caching separate cleanly by URI, docs group naturally. **Cons:** multiple URIs for one business resource; requires managing canonical links, client migration, and v1/v2 lifecycles.

### 10.2. Version in request header

~~~http
GET /orders/ord_901 HTTP/1.1
Host: api.example.test
API-Version: 2
~~~

**API-Version** here is a **custom header in this example contract**, not a mandatory HTTP standard header. When responses vary by header, HTTP caching must track variants accurately: responses may need **Vary: API-Version** per HTTP caching rules, and CDNs must honor it. **Vary never replaces authorization or personal data policies.**

### 10.3. Version via media type

~~~http
GET /orders/ord_901 HTTP/1.1
Accept: application/vnd.example.order.v2+json
~~~

The server selects a representation from **Accept** and returns a matching **Content-Type**; when cached, variants must differentiate by influencing headers like Accept, e.g., **Vary: Accept**. A request whose `Accept` cannot be satisfied may receive **406 Not Acceptable** per protocol. For request bodies, an unsupported **Content-Type** can trigger **415 Unsupported Media Type**.

These media type names are design examples. Do not change `Content-Type` arbitrarily or assume clients understand new media types automatically. Document version negotiation, fallbacks, and unsupported-version errors.

### 10.4. Version via query parameter

~~~http
GET /orders/ord_901?api_version=2 HTTP/1.1
~~~

Here the version is **part of the target URI/query**, so `Vary` is not needed for that query param itself. Still, manage query keys, caching, links, and defaults carefully. Never let a CDN strip **api_version** from cache keys if v1/v2 responses differ.

### 10.5. Never let default behavior change unexpectedly

If **GET /orders** omits a version selector, the contract must state the default version, whether it can change, and who is affected. Flipping the default from v1 to v2 unannounced breaks clients even though versioned URIs remain online.

Ideally, clients **explicitly select a stable version** and the server rejects unsupported versions clearly. Never force clients to infer contract behavior from **deployment build IDs**, since builds change daily while contracts stay constant.

## 11. OpenAPI and documentation are not the same three version axes

An OpenAPI document may contain:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 2.0.0
servers:
  - url: https://api.example.test/v2
~~~

Three distinct meanings appear here:

- **openapi: 3.1.0** specifies the **OpenAPI specification version** used by the file; not Order API v3.1.0.
- **info.version: 2.0.0** is the API documentation/definition version managed by the team's convention; document how it relates to contract lifecycles.
- **server URL /v2** is the **published endpoint path** in the example.

None of those three indicates **container release R38** or **database schema S42**. An API can maintain multiple OpenAPI specs (v1/v2), regenerated across many builds without creating new contract versions.

### 11.1. Documentation versions and contracts can validly move at different paces

Fixing a typo in an OpenAPI description updates the **document revision** without changing behavioral API contracts. Conversely, a behavioral change absent from OpenAPI is **documentation drift**, requiring fixes and tests. Maintain:

- An authoritative contract source with versions and changelogs.
- Automated verification checking docs against deployed endpoints.
- Traceability showing which build/release implements which contracts.
- Deprecation/sunset announcement schedules and effective dates.

Clients should not assume "a freshly generated OpenAPI file today means a major API break"; inspect the contract diff and doc versioning rules.

## 12. Contract lifecycle: introducing, maintaining, retiring

A v1 contract can live for years across dozens or hundreds of server builds. To migrate v1 to v2 without cutting off clients, manage **contract lifecycles** independently of **software release lifecycles**.

| Stage | Meaning to callers | Provider responsibility |
| --- | --- | --- |
| **Draft/preview** | Not yet a stable contract or restricted use | Publish experimental scope and change conditions |
| **Active/supported** | Supported under published contract and SLA | Maintain compatibility, bug fixes, security, and operations |
| **Deprecated** | Still functional yet discouraged; migrate to new version | Provide roadmap, migration guide, expected end date |
| **Sunsetting** | Approaching end of support/availability on published schedule | Send warnings and final action guidance |
| **Retired** | No longer supported or handled per retirement policy | Return error/redirect per contract; never silently serve v2 under v1's name |

These state names are product process examples, not mandatory HTTP enums. **Deprecated** does not mean **immediately offline**. API v1 can stay deprecated yet continue serving requests during the published transition window. Support windows depend on commercial agreements, security, and operational capacity.

### 12.1. Migration guides must explain more than changing URLs

Suppose v1:

~~~json
{
  "total_amount": 500000,
  "status": "confirmed"
}
~~~

and v2:

~~~json
{
  "total": {
    "amount_minor_units": 500000,
    "currency": "VND"
  },
  "status": "confirmed"
}
~~~

A guide must not merely say "switch **/v1** to **/v2**". Detail:

- Which fields were renamed, retyped, restructured, or removed.
- How required/optional request fields, nulls, and defaults changed.
- Currency units and conversions: when conversion is **exact** vs impossible automatically.
- New enums/error codes/HTTP statuses and unknown-value policies.
- Pagination, ETag/If-Match, idempotency keys, and retry usage.
- Auth/authorization, webhook/event, and callback changes.
- Testing docs, request/response examples, regression tests, and completion deadlines.

**API contract migration** means clients updating how they communicate. **Database schema migration** means the provider updating storage structures. Both may belong to one initiative, yet **do not have to happen on the same day or share version numbers**.

### 12.2. How to support old clients?

| Approach | Fits when | What must be guarded |
| --- | --- | --- |
| **Two v1/v2 adapters in one service** | Shared domain, manageable contract differences | Both versions must be tested independently |
| **Gateway routing to separate implementations** | Large contract divergence or risk isolation needed | Avoid diverging data or business logic |
| **Compatibility translation layer** | Internal v2 expresses all v1 semantics | Do not pretend unrepresentable data converts cleanly |
| **Coordinated lockstep client upgrade** | Internal callers or few controllable partners | Control cutover, rollback, downtime, and version pinning |

Never build a **v1 adapter** just to emit old-shaped JSON with wrong semantics. For example, if v2 allows multi-currency payments, v1 requests unable to represent USD need an explicit policy instead of silently stripping currency.

### 12.3. Announce deprecation and sunset across multiple channels

Depending on the ecosystem, providers use docs, changelogs, technical emails, partner dashboards, or HTTP deprecation/sunset metadata. **Every signal must publish clear semantics and real dates**; clients should not depend on poorly supported custom headers alone.

Useful minimum details:

1. **Which versions**, endpoints, media types, or event types are affected?
2. **Deprecation date** and **target end-of-support date**, if decided.
3. Replacement version and migration guide.
4. Behavioral differences capable of breaking clients.
5. Test environments and result reconciliation methods.
6. Who to contact when migration is blocked.

If an urgent vulnerability forces earlier shutdown, manage exceptions and notices per security policy rather than treating normal timelines as immutable in every scenario.

## 13. Data compatibility across events, webhooks, and files

HTTP APIs v1/v2 are not the only contracts in an integration platform. Event consumers, webhook receivers, and file import/export jobs also decode data by **format/schema version**. Teams may deploy new publishers while old consumers stay running.

### 13.1. Producer–consumer compatibility

| Event schema change | Consumer risk | Evaluation |
| --- | --- | --- |
| Add optional field | Strict consumers may reject unknown fields | Check unknown-field rules and schema format |
| Remove published field | Old consumers miss required data | Usually keep old version or upgrade consumers first |
| Rename field | Data loss on deserialization | Use time-bound adapter/alias or new version |
| Change type number → string | Old consumers fail parsing or miscalculate | Assess breaking impact; test across languages |
| Add new event type | Consumers encounter unknown event type | Need unknown-event policy without misreporting |
| Change meaning of existing event | Consumers trigger wrong side effects | Treat as severe semantic change |
| Change partition/ordering key | Event ordering changes despite identical schema | Test state machines, dedup, and ordering |
| Change schema registry compatibility mode | May block or allow unsafe formats | Understand backward/forward/full modes and limits |

**Backward/forward compatibility** must clarify **who is reader and who is writer**. One common interpretation:

- **Backward-compatible reader:** **new** program reads **old** data.
- **Forward-compatible reader:** **old** program reads **new** data.

Terminology varies across schema/registry technologies; in contracts and tests, state explicitly **new reader/old writer** or **old reader/new writer**. During rolling deployments and message replays, **both directions** or adapters usually require verification.

### 13.2. New readers must read historical data

With event sourcing or long-lived file archives, data can persist for years across code releases. For example:

~~~text
2019: order.created event schema v1
2023: order.created event schema v2
2026: order.created event schema v3
~~~

If a consumer running build R40 wants to **replay history from 2019**, it cannot understand only v3 unless old data was safely migrated. Options:

1. Keep decoders for v1/v2/v3 mapping into a **canonical internal model**.
2. Use **upcasters** transforming old event payloads into the new model before processing.
3. Run verified storage migrations with audits, checkpoints, and recovery plans.

Adapter example transforming formats without mixing in HTTP versions:

~~~typescript
type StoredEvent =
  | {
      schema_version: 1;
      order_id: string;
      amount_vnd: number;
    }
  | {
      schema_version: 2;
      order_id: string;
      total: { amount: number; currency: string };
    };

type NormalizedEvent = {
  orderId: string;
  amount: number;
  currency: string;
};

function normalizeEvent(event: StoredEvent): NormalizedEvent {
  if (event.schema_version === 1) {
    return {
      orderId: event.order_id,
      amount: event.amount_vnd,
      currency: "VND"
    };
  }
  return {
    orderId: event.order_id,
    amount: event.total.amount,
    currency: event.total.currency
  };
}
~~~

This TypeScript snippet shows **event format normalization** from v1/v2 to a unified internal model. In production, inputs are untrusted runtime data requiring validation before assuming the union type. When old data lacks information for exact conversion, **never fabricate new values**; define a policy for unconvertible records.

### 13.3. Event versions do not solve duplicates or out-of-order delivery

A consumer can parse event schema v2 properly yet still process **order.confirmed** twice under at-least-once delivery, or process an older event after a newer one. Also include:

- **event_id** for deduplication.
- **aggregate_id/tenant_id** and permission/scope checks.
- **aggregate_revision/sequence** if the system publishes ordering guarantees.
- **Idempotent side effects** and state-transition rules.
- Retries, dead-letter handling, and reconciliation.

**`schema_version = 2` is not `event sequence = 2`.** A schema can remain v2 across millions of events with distinct sequences. Meanwhile, order revision 17 can emit a format v2 event; the two numbers are unrelated.

### 13.4. File imports/exports also carry format versions

A CSV file with header **order_id,amount_vnd** differs from a later file with **order_id,amount,currency**. Even if the export API stays at **/v1/exports**, the returned file format changed; if file format is part of the contract, changes need versioning or format selection parameters, plus old-reader tests.

A 202 response creating an export only confirms task acceptance; it does not state which file schema will be produced unless documented. Include **format_version** in requests or result metadata when supporting multiple formats.

## 14. Observing and handling errors when versions are incompatible

A client calling API v1 during an R40 rollout might encounter **404**, **406**, **415**, **400**, **409**, or 5xx depending on the failure. Never lump everything into **"version mismatch"**: that message does not tell callers whether to fix their request or contact the provider.

| Scenario | Layer failing | Response or action to consider |
| --- | --- | --- |
| Client requests unsupported URI /v3 | Contract/routing | 404 or unsupported-version error per contract, guiding to active versions |
| Client sends Accept for unprovided media type | Content negotiation | **406 Not Acceptable** if no matching representation exists |
| Client sends unsupported request Content-Type | Contract/request format | **415 Unsupported Media Type** when appropriate |
| Client omits required field per selected contract | Validation | 400/422 per API rules; never auto-upgrade version |
| Client uses new enum value unsupported by old server | Version rollout or validation | Prevent non-deterministic pod errors; reply clearly within contract bounds |
| PATCH with stale ETag | Data revision / HTTP precondition | **412 Precondition Failed** per If-Match, not an API version error |
| Operation forbidden by order status | Business state | **409 Conflict** or contract error |
| New pod fails to read old record | Data compatibility / implementation | **Provider bug** needing migration/adapter fix, never blame client |
| Consumer fails on historical v1 event schema | Data/event compatibility | Route to recovery/adapter workflow; never mark event processed |

These statuses illustrate contextual decisions; publish a **consistent error contract**. Notably, **409/412 do not mean "wrong API version"** in order updates: they denote state conflicts or HTTP preconditions on a resource.

### 14.1. Problem Details for contract version errors

Example from an API with an explicit version policy:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-api-version",
  "title": "Unsupported API version",
  "status": 400,
  "code": "UNSUPPORTED_API_VERSION",
  "detail": "The requested version is not supported on this endpoint.",
  "supported_versions": ["1", "2"]
}
~~~

**400** is one design option when versions pass via API-defined parameters/headers; for non-existent versioned paths or Accept selection, apply matching routing/negotiation semantics. **code** and **supported_versions** are API example extensions, not mandatory Problem Details (RFC 9457) fields.

Never return internal build lists, DB schema states, or migration tables in public responses just to explain API version errors. Callers need **valid interfaces**; detailed deployment info belongs in authorized telemetry/support tools.

### 14.2. Telemetry must record all axes without exposing sensitive data

An illustrative internal log:

~~~json
{
  "request_id": "req_301",
  "route": "GET /v1/orders/{id}",
  "api_contract_version": "v1",
  "deployment_release": "R38",
  "database_schema_revision": "S42",
  "operation": "order.read",
  "status": 200,
  "timestamp": "2026-11-27T08:12:00Z"
}
~~~

For specific incidents, add authorized **config revision**, **feature flag cohort**, **region/pod**, event payload type, migration phase, or record revision. However:

- Never log bearer tokens, access keys, passwords, or raw requests with personal data.
- Scope telemetry read access by tenant and operations team.
- Never turn **request_id, order_id, or user_id** into unbounded metric labels.
- Never treat logs as final business truth; reconcile against authoritative databases/state.

If 5xx appears only on **build R38, API v1, schema S42** and not on R37, separate axes isolate incidents far faster than an ambiguous "version=2".

## 15. Test matrix: cross-checking contracts, builds, and data

Testing must cover **compatibility intersections**, not solely new build + new DB or new contract + new client.

### 15.1. Matrix by change scenario

| Test scenario | Expectation |
| --- | --- |
| Build R38 serves API v1 and API v2 | Each route/representation satisfies its contract over shared domain state |
| Builds R37 and R38 concurrently serve /v1 | Clients observe compatible behavior regardless of which pod answers |
| Internal performance-only patch deploys | Does not bump /v1 to /v2 when contract is unchanged |
| DB adds optional column | Old build does not crash; new build handles nulls/old rows |
| Mid-backfill | No 500s or wrong currency conversion on unmigrated rows |
| New build writes then old build reads | No data loss or misinterpretation during coexistence |
| Old build writes then new build reads | Fallbacks/adapters work accurately without inventing missing data |
| Binary rollback after enabling new feature | Safe read path exists or rollout blocked before incompatible writes |
| Drop DB column post-migration | Zero remaining builds/workers/scripts depend on old column |
| Add v1 response field | Tolerant clients ignore unknowns; strict clients detected and handled |
| Add new enum | Safe client unknown handling; unknown never assumed successful |
| Change currency unit in v2 | v1 retains promised unit/semantics |
| /v1 and /v2 parsers accept different fields | Both reject unauthorized fields and maintain invariants |
| GET then PATCH with stale If-Match | 412 per HTTP precondition; not confused with unsupported API version |
| Launch API v2 without bumping event contract | Event consumers do not silently receive HTTP v2 shapes as event v2 |
| Event v2 publisher while old consumers run | Verified adapters/compatibility or ordered rollout |
| New consumer replays historical v1 events | Decoders/upcasters read accurately without corrupting amounts or times |
| Webhook retry during rolling deployment | Deduplication and signatures remain valid across builds |
| CDN caches versions via Accept/API-Version | Caches never serve v1/v2 bodies across variants |
| Deprecated v1 during support window | V1 still honors contract without silently returning v2 |
| Client requests unsupported version | Structured error/HTTP status matching negotiation or routing |

### 15.2. Consumer-driven contract testing

For critical clients, **consumer-driven contract tests** help detect when a provider alters relied-upon responses or semantics. However:

- Tests must reflect **real contracts**, not legitimize client reliance on unpromised behavior.
- A JSON schema test alone misses changes in **currency units, permissions, or business states**.
- Each supported v1/v2 contract needs its own test suite.
- Test **old client with new provider** and **new client with new provider** across committed clients.
- During multi-build rollouts, test combinations of **old/new builds, intermediate schemas, and historical data**.

A pipeline running only R38 unit tests on a clean fresh DB will miss bugs on unbackfilled rows, historical events, or long-lived v1 clients.

### 15.3. Testing with old and new data fixtures

Prepare fixtures simulating:

~~~text
order A: old-schema row, unbackfilled, revision 3
order B: new-schema row, VND, revision 17
order C: new-schema row, USD, revision 4
order D: boundary data (null, missing field, unrecognized enum)
event E: historical schema v1
event F: newly emitted schema v2
~~~

Test **every adapter layer** against these fixtures. For Order C, if API v1 cannot represent USD, expected behavior must follow published rules, **never forcing it into a bogus VND figure**. For Event E, new consumers need decoders or migration policies matching support targets.

### 15.4. Testing failovers, rollbacks, and race conditions

Test at key milestones:

~~~text
T0: Deploy expand migration S41
T1: Deploy 5% build R38
T2: Start dual-write and backfill
T3: Deploy 100% R38
T4: Enable new feature writing R38-only data
T5: Run contract migration S43
~~~

At **every milestone**, ask:

1. To which builds can the application safely roll back **without corrupting data**?
2. Can old writers still save records without wiping out new fields?
3. Which workers and consumers still use the old schema?
4. Does served API v1 still satisfy its full contract?
5. When two concurrent requests edit the same record, do versions/ETags/transactions protect it?
6. If event publishing fails or events redeliver, are records lost or duplicated?

Until every step is verified, pause in a recoverable state rather than dropping columns or flipping compatibility-breaking flags.

## 16. Decision process for API changes

Before implementing a feature request, follow this sequence:

1. **List externally visible changes:** URLs, fields, enums, errors, auth, ordering, quotas, events, webhooks, file formats, semantics.
2. **Classify contract impact:** internal-only, contract-compatible, or breaking.
3. **Identify supported contract versions and active callers:** which clients must upgrade, and are any outside direct control?
4. **Design new representations and legacy adapters:** prevent DB entities from leaking into responses.
5. **Map data schemas and every reader/writer:** services, cron jobs, workers, reports, event consumers, and partner systems.
6. **Design transitional migrations:** expand, backfill, dual-read/write, data verification, contract.
7. **Build a build-to-data compatibility matrix**, including rollback/roll-forward paths.
8. **Execute multi-axis tests:** old/new clients, old/new builds, old/new data, old/new events.
9. **Roll out in phases:** safe migrations, canaries, metrics, and gated feature flags.
10. **Publish new API contract if needed**, migration docs, support timelines, and error behaviors.
11. **Monitor post-rollout:** error rates by contract/build/schema, data anomalies, field usage, un-migrated clients, and event replays.
12. **Clean up old paths only when unreferenced**, backed by observational evidence and lifecycle agreements.

### 16.1. Good release documentation has two separate sections

**Caller-facing section** states what integrators must do:

~~~text
Order API contract v2
- Endpoint: /v2/orders
- total_amount (v1) replaced by total.amount_minor_units + currency
- Unknown status: clients must apply safe fallback policy
- v1 support window: per official announcement
- Migration guide, sandbox, error and status examples
~~~

**Internal deployment section** states what SREs and DBAs need:

~~~text
Application release R38
- Supports API contracts v1 and v2
- Requires DB schema S41 or S42
- Backfill may be incomplete; read fallback enabled
- Compatible with R37 during rolling deployment
- Do not enable USD writes until old readers are removed
- Rollback to R37 only while no incompatible records exist
~~~

Each section serves a different audience. Never force clients to read SQL migrations to learn how to call v2, and never let operations assess rollbacks solely because "the API is still called v1".

## 17. Applied scenario: evolving a single-currency API to multi-currency

A business runs **/v1/orders** for partners for two years. Contract v1 specifies:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "id": "ord_901",
  "status": "confirmed",
  "total_amount": 500000
}
~~~

Per v1 docs, **total_amount** is whole VND. Java/TypeScript clients compiled v1 schemas into closed types. Later the business wants to support **USD** orders and introduces contract v2:

~~~http
GET /v2/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "id": "ord_901",
  "status": "confirmed",
  "total": {
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

The engineering team proposes:

1. Run migration **S42** adding **amount_minor_units** and **currency**, then backfill historical VND rows.
2. Deploy build **R38** capable of serving both v1/v2; old build **R37** understands only v1.
3. Canary R38 at 10% traffic, then scale to 100%.
4. Enable USD order creation once R38 looks stable.
5. Drop **total_amount** and roll back to R37 if any problem arises.
6. A new worker emits **order.confirmed** with **schema_version: 2**.

During testing, issues surface:

- **Client A** still calls /v1 and rejects unknown response fields.
- **Client B** tests /v2, lacking clear policy when encountering unsupported currencies.
- **Pod R37** still serves a small fraction and reads new rows yet cannot understand USD orders.
- **Payment worker** emits schema v2 events, while the accounting consumer understands only event schema v1.
- A **PATCH /v1/orders/ord_901** arrives carrying If-Match for revision 17 when the order is already at revision 18.
- Operations plans to roll back binaries to R37 after USD records were written.

### 17.1. Analysis questions

1. In this scenario, which version axes correspond to **v1/v2**, **R37/R38**, **S42**, event **schema_version 2**, and **order revision 17/18**?
2. Why does adding a currency column to the DB **not force** Client A to switch URLs to v2?
3. Can currency be added to v1 responses? What conditions determine compatibility?
4. Can R38 serve v1/v2 from the same orders table? Which adapters and invariants are needed?
5. While R37 remains live, should R38 be allowed to write USD orders immediately? Why?
6. When a client PATCHes with a stale **If-Match**, what issue should the response report? Is it an unsupported API v1 error?
7. Does event schema v2 imply HTTP API v2? How do you keep the accounting consumer working?
8. Why can the proposal to **drop `total_amount` and roll back to R37** be unsafe?
9. If a partner's strict client rejects unknown fields, how should the provider handle v1 response changes?
10. Design at least eight test cases spanning builds, schemas, VND/USD data, and v1/v2 contracts.
11. If retiring v1 becomes necessary, what must the migration notice include?
12. Must the API version bump whenever order revision increments? Explain.

### 17.2. Reference answers

**Q1 — Classifying the axes properly:**

| Value | Meaning |
| --- | --- |
| **/v1, /v2** | HTTP Order API contract version |
| **R37, R38** | Implementation/deployment version |
| **S42** | Database schema version/migration stage |
| **event schema_version 2** | Data format version and event contract with consumers |
| **order revision 17, 18** | Record/resource state revision for concurrency |

**Q2–4 — Maintaining API v1:** The service can read from S42 and use an adapter to return **total_amount** in v1's VND meaning. Client A needs no knowledge of new columns. Fields can be added to v1 **only if contracts and client ecosystems allow**; for strict Client A, keeping v1's exact shape or offering a clear compatibility path is safer. R38 can serve both v1 and v2 from one table provided all requests/responses are validated and mapped properly without leaking internal fields or breaking tenant isolation.

**Q5 — USD orders and old builds:** Do not enable writing data R37 cannot understand while R37 still reads those rows, unless verified isolation/compatible reading is in place. Upgrade all affected readers/writers to understand the new data before enabling, not just most API pods.

**Q6 — Revisions and ETags:** When **If-Match** uses an old ETag on the same resource, the HTTP precondition fails; **412 Precondition Failed** fits. This is a **resource update precondition conflict**, unrelated to whether the client used contract v1 or v2.

**Q7 — Events:** HTTP API v2 and event schema v2 have independent lifecycles. Keep publishing event schema v1 for old consumers, translate in an adapter, or upgrade consumers to handle v1/v2 before switching publishers. Test replay if historical events exist.

**Q8 — Rollback:** R37 may depend on the deleted `total_amount` column or fail on new USD orders. Binary rollback **does not roll back data schemas or committed records**. Keep old columns until transition finishes and promise rollbacks only within verified scopes; after breaking data writes, roll-forward may be required.

**Q9 — Strict clients:** Verify whether v1 contracts specify open or closed schemas; run consumer-driven tests and publish formal notices. Never enforce the assumption "adding fields is definitely non-breaking" when supported callers break.

**Q10 — Test examples:** R37+S42 reading unbackfilled VND; R38+S42 reading old and new VND; R38 serving /v1 exact old shape; R38 serving /v2 with currency; R37 reading R38-written data within allowed bounds; enabling USD after old readers retire; v1 consumer receiving events from new publisher; R38 replaying v1 events; stale If-Match PATCH receiving 412; rolling back to compatible build while USD feature is off; checking tenant/permissions across both API versions.

**Q11–12 — Lifecycle:** A v1 retirement notice needs timelines, affected endpoints, contract diffs, migration guides, test environments, and support contacts. **Order revision increments are merely resource state changes**; they are never a reason to bump /v1 to /v2.

## 18. Summary and version-distinction checklist

Whenever you see a value called **version**, ask:

| Quick question | If the answer is... | It is usually |
| --- | --- | --- |
| Which interface shape/behavior is the caller selecting? | /v1, /v2, media type v2 | **Contract version** |
| Which artifact is the system executing? | Git SHA, build R38, deployment release | **Implementation version** |
| Which tables/columns/constraints does the DB have? | Migration 42, schema S42 | **Data schema version** |
| Has the record changed since the caller read it? | revision 17/18, ETag/If-Match | **Record revision / validator** |
| Which format decodes this event or file? | schema_version 2 | **Data format version / event contract** |
| At which point-in-time does this query observe data? | snapshot_id, as_of, sequence | **Snapshot/checkpoint** |

Key principles:

1. **Never equate API contract version with build release.** Bug fixes or server optimizations rarely require bumping major API versions if callers still receive the promised contract.
2. **Never equate API contracts with database schemas.** APIs are external interfaces; persistence can evolve behind adapters without changing contracts.
3. **Never equate record revisions with API versions.** ETag/If-Match controls conditional resource updates, not whether JSON uses v1 or v2.
4. **Event schemas have their own versions.** They represent data formats and event-channel contracts, independent of HTTP API versions.
5. **Breaking changes break observable expectations**, occurring in semantics, permissions, errors, enums, and timing—not only JSON fields.
6. **One build can serve multiple contracts**, and one DB schema can serve multiple concurrent builds; test all combinations.
7. **Safe migrations require compatible intermediate states.** Expand, backfill/adapt, verify, and contract/remove only when zero dependencies remain.
8. **Code rollbacks do not rewind data.** Inspect all data written by new builds before reverting to older builds.
9. **Legacy client support is a time-bound lifecycle commitment with clear policies**; retirement requires notices, guides, and migration tests.
10. **Compatibility matrices and per-axis telemetry** isolate bugs in rolling deployments, historical data, and asynchronous events.

**Design principle:** For every change, write three separate lines: **"What contract does the caller see?"**, **"Which build is executing?"**, and **"Which data/schemas must be read and written?"** When those three questions have independent answers and cross-cutting tests, systems can evolve rapidly while keeping integration contracts stable.
