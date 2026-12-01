# Distinguishing Mandatory Requirements from Convenience Features

## 1. Opening Scenario: A Feature-Rich Database Can Be the Wrong Choice

A Java team is selecting a database for an ordering system. During the meeting, various opinions come up:

- "Having a nice admin UI makes work easier."
- "It must support full-text search, because we might need it later."
- "Confirmed order data must not be lost during a single-node failure under the committed durability policy."
- "The application needs to read orders by `(tenantId, orderId)` with p99 under 100 ms at target load."
- "Ideally it has a reactive client."
- "Placing orders and reserving inventory must follow the rule of never overselling available stock."
- "The team only has two operations engineers and cannot be on-call 24/7 to manually fix a complex distributed cluster."

If the team scores every statement equally, a product with a polished UI, lots of new APIs, and attractive documentation might beat a product that satisfies far more critical data conditions. A high average score **cannot compensate** for lacking protection on a payment operation or lacking a sufficiently safe operational model.

This lesson in **Database NoSQL → Evaluation and Selection → Distinguishing Mandatory Requirements from Convenience Features** builds a verifiable evaluation approach: determining which requirements must be satisfied for an option to be considered, which provide benefits that can be traded off, and how to use evidence instead of impressions from a feature checklist.

---

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **mandatory requirements**, **should-have requirements**, **convenience features**, and **unvalidated ideas**.
2. Turn vague statements into testable criteria with specific numbers, scope, and conditions.
3. Separate business requirements from proposed technical solutions.
4. Categorize criteria across **data correctness**, security, durability, consistency, performance, operations, cost, and development.
5. Determine which capabilities must be supported directly by the storage engine and which can be built in the application tier.
6. Use **hard gates** to eliminate options that fail essential conditions before scoring convenience.
7. Apply a weighted matrix only to options that pass the gates.
8. Compare NoSQL families by workload, not merely by product marketing.
9. Design evidence: supporting docs, proof of concept, fault tests, benchmarks, and restore drills.
10. Document assumptions, residual risks, compensating costs, and decision revisit conditions.
11. Write a transparent ADR/decision record for a Java team.
12. Execute a decision to select, reject, or defer selecting a product.

## 3. What Is a Mandatory Requirement?

A **mandatory requirement** (*must-have*, *non-negotiable requirement*) is a condition such that if it is not met within the defined scope and evidence, the option is **ineligible** for deployment on the workload under consideration.

Example:

> "For the payment confirmation endpoint, two charge transactions must never be created for the same idempotency key, even when the client retries after a timeout."

This is a business invariant. If an option lacks a reliable way to enforce and verify it, a nice UI or fast read speed will not let it pass.

A requirement should only be labeled mandatory when there is at least one clear reason:

- **Violation is unacceptable:** causes financial loss, data leaks, contract breaches, or broken business invariants.
- **Explicit commitment exists:** SLO/SLA, RPO/RTO, operational limits, or applicable legal requirements.
- **No viable compensating control exists within the accepted budget/risk.**
- **Required for the system to run:** supported driver/runtime, core queries executable at target scale.

**Mandatory does not mean "I really like this feature."** Personal preference does not by itself create an exclusion condition.

## 4. What Is a Convenience Feature?

A **convenience feature** (*nice-to-have*) reduces effort, improves developer/operator experience, or opens extra options, yet lacking it **does not break core requirements** and acceptable alternatives exist.

Examples:

- A visual admin UI instead of a CLI/API that is already safe enough.
- A reactive SDK when the application currently only needs a synchronous driver and still meets load targets.
- Built-in dashboarding tools when metrics can be exported via OpenTelemetry/Prometheus.
- Built-in vector queries when semantic search demand has not been confirmed.
- Fewer steps to change schemas when migration frequency is low and the current process is acceptable.

A feature can shift from **convenience** to **mandatory** when conditions change. If a system has only two operators and no suitable managed service, automated backups or operational support may become a blocking criterion.

## 5. There Are More Than Two Labels

A pragmatic classification table:

| Category | Meaning | Usage in Decision |
| --- | --- | --- |
| **Must-have** | Missing it makes the option unacceptable | Pass/Fail/Unknown gate |
| **Should-have** | Important; lacking it requires explicit cost/risk mitigation | High priority after gates |
| **Could-have** | Beneficial when cost is appropriate | Lower-weight scoring |
| **Won't-have now** | Out of current scope | Do not use for artificial bonus points |
| **Hypothesis** | No evidence of demand yet | Log backlog/trigger to verify |

MoSCoW is a way to communicate priority, **not a substitute for technical evidence**. In particular, `Must` requires concrete verification conditions, not just a label in a table.

### 5.1. Do Not Turn Everything into a Must

If every feature is mandatory, no candidate passes. Force each requester to answer:

> "If this were missing while all data, access controls, and SLOs remained correct, why couldn't the system ship?"

If there is no solid reason, consider downgrading to `Should` or `Could`.

## 6. A Requirement's Scope Determines Its Priority

The same capability can be mandatory in one workflow yet a convenience in another:

| Capability | Payment System | UI Cache |
| --- | --- | --- |
| No loss of ACKed data per contract | Usually an essential condition | May not be needed if cache refills |
| Multi-record atomicity | May be critical | Usually unnecessary |
| Automatic TTL | May only help housekeeping | May be a critical requirement |
| Full-text search | Barely relevant | Unnecessary if cache is lookup-only |
| Automatic failover | Per RTO/SLO | Depends on cache-miss fallback |
| Primary key lookup | Core | Core |
| Restorable backups | Essential for source data | May choose rebuild |

**Do not assign labels once for the entire enterprise and apply them to every use case.** Evaluate per domain and data path.

## 7. Distinguish Needs from Proposed Solutions

A statement that sounds like a requirement but is actually a technology choice:

> "We must use MongoDB because the data is JSON."

That is a **proposed solution**, not a requirement. The actual need might be:

> "The application stores a document with up to 40 flexible fields, reads by `(tenantId, documentId)`, updates a few fields, and changes schema roughly once per quarter."

Once the need is expressed properly, you can compare a document DB, key–value store, RDBMS JSON, or other solutions.

### 7.1. Questions to Ask

- What does the user need to accomplish?
- Without feature X, what **truly** becomes impossible?
- Is there an alternative approach?
- If so, what is the additional cost and what risks arise?
- How is success measured?
- Who is responsible for verifying it?

Do not reject a system for lacking a named API without checking whether the business goal can be satisfied through another model.

## 8. Separate "Product Has It Built-In" from "System Must Achieve It"

Example requirement:

> "The system must provide read-your-writes for the order confirmation screen."

This **does not require** the database to have an option literally named `READ_YOUR_WRITES`. The system can achieve it via primary routing, session consistency, version tokens, or an appropriate read path.

Conversely:

> "The system must support multi-record transactions."

This may be a real need, yet before eliminating a database lacking native transactions, ask whether reshaping the data model so the same aggregate updates atomically in a single record satisfies the invariant.

### 8.1. Two Verification Layers

```text
System-level MUST:
  The application must preserve the inventory invariant.

Candidate-level capability:
  Native transaction? Conditional write? LWT?
  Aggregate design? Application protocol?
  Cost, complexity, recovery semantics?
```

A workaround only counts as `PASS` when it has **an appropriate design, cost estimate, and tests**. "We can probably just write a few extra lines of Java" is not evidence.

## 9. Classifying Sources of Requirements

Common sources:

1. **Business invariants:** no double charges, no cross-tenant reads, no negative inventory overselling.
2. **Customer commitments:** p99, availability, data residency, restore time.
3. **Legal/contractual:** retention, right to erasure, audit, encryption per applicable scope.
4. **System constraints:** Java runtime, network boundary, deployment region, existing workload.
5. **Organizational capacity:** number of ops engineers, on-call budget, backup experience.
6. **UX/dev preferences:** console, SDK ergonomics, local emulator.
7. **Future expectations:** vector search, multi-region, real-time analytics, graph traversal.

Every requirement needs an **owner and evidence source**. Never invoke "by law" without identifying which regulation applies to the specific data, country, industry, and contract.

## 10. Writing Criteria in Testable Form

A template:

```text
[ID] <Requirement Name>
Level: Must / Should / Could
Source/owner: <authoritative person or document>
Scope: <API, collection, region, tenant tier, environment>
Test conditions: <load profile, failure model, data>
Acceptance threshold: <value and measurement method>
Verification method: <docs, test, audit, POC>
Compensating control: <if any>
Evidence status: PASS / FAIL / UNKNOWN
```

### 10.1. From Vague to Concrete

| Vague | More Testable |
| --- | --- |
| "Must be fast" | Point lookup p99 below threshold at defined load and dataset |
| "Must be stable" | During a single-node loss test, write disruption duration does not exceed threshold |
| "Must not lose data" | Writes ACKed under durability class X must survive fault model Y |
| "Must be secure" | Zero cross-tenant reads/writes in negative test suite |
| "Must scale" | Scaling data to size D and QPS Q still meets SLO |
| "Easy to operate" | Recovery drill executed by the team succeeds within RTO |
| "Cheap" | 3-year TCO across traffic/replication/backup under budget |
| "Easy Java integration" | Driver supports current Java runtime, TLS, and topology mode |

**Thresholds are not decorative numbers.** They must come from SLOs/capacity plans/business constraints and be verified with representative load.

## 11. Hard Gate: Candidate Elimination Conditions

Given mandatory requirements \(M=\{m_1,m_2,\ldots,m_n\}\), an option \(x\) is eligible only when:

\[
Eligible(x)=\bigwedge_{i=1}^{n}Pass(x,m_i)
\]

In practice, use three states:

```text
PASS    Sufficient evidence of compliance
FAIL    Evidence of non-compliance
UNKNOWN Insufficient evidence
```

If `FAIL` → reject for that scope. If `UNKNOWN` → **not yet eligible for approval**; run further tests or handle risk through an authorized process. Never mark `UNKNOWN` as `PASS` just to hit a deadline.

### 11.1. Do Not Offset a Hard Gate with Bonus Points

A product scoring 95/100 on convenience features yet failing tenant isolation must not beat a product scoring 70/100 that meets every Must.

### 11.2. Avoid Biased Gate Definitions

Wrong:

```text
MUST: MongoDB aggregation pipeline
```

Better if the business needs:

```text
MUST: Compute revenue by tenant/day
      within specified latency and freshness.
```

Unless the system is already locked to a specific API due to proven compatibility constraints.

## 12. Example Criteria Set for a Java Order Service

| ID | Type | Criterion | Verification Method |
| --- | --- | --- | --- |
| M01 | Must | Never create two Orders for the same operation ID | Race + timeout/retry tests |
| M02 | Must | Tenant A cannot read/write Tenant B's data | Authorization negative tests |
| M03 | Must | Inventory updates preserve invariants under concurrency | Conditional transaction/CAS tests |
| M04 | Must | Point lookup meets p99 per SLO under N−1 load | Load test with representative data/skew |
| M05 | Must | Source data recoverable within committed RPO/RTO | Restore drill |
| M06 | Must | Java/JDK/auth/TLS/topology driver supported | Compatibility matrix |
| S01 | Should | Self-service report export without excessive complexity | Workflow/cost test |
| S02 | Should | Clear permission management admin UI | Operational evaluation |
| C01 | Could | Built-in GraphQL integration | Prototype |
| C02 | Could | Built-in vector search | Future-feature trial |

These IDs and thresholds are examples, **not pre-baked requirements for every ordering application**.

## 13. A Must-Have Must Test the Final State, Not Just API Existence

A database having a `transaction` API does not prove the ordering workflow preserves invariants under current usage.

You must check:

- Which records/shards does the transaction scope cover?
- Does the isolation level prevent the anomalies the application cares about?
- How are retries and timeouts after commit handled?
- Is the write durability config right?
- Are external side effects protected by outbox/idempotency?
- What are performance and cost under real concurrency?
- Can recovery lose data relative to the contract?

**Having a feature name ≠ meeting the requirement.**

## 14. When a Workaround Can Satisfy a Must

Suppose system A lacks atomic transactions across two collections in the deployment mode, yet supports conditional atomic writes on a single item.

If the domain allows folding the entire invariant into one aggregate item, the approach may be valid:

```text
Inventory aggregate:
  productId
  available
  reserved
  version

Reserve(q):
  conditional write if available >= q
```

However, you must check item size, contention, write throughput, partition hotspots, schema, timeouts, and deduplication. If a payment must update multiple distinct authoritative ledgers atomically, collapsing into one item may be unsuitable.

### 14.1. The Price of a Workaround Is a Criterion

```text
Engineering effort
Operational burden
Additional service
Risk of divergence
Recovery playbook
Testing complexity
Long-term maintenance
```

Do not mark `PASS` if the workaround depends on a new system the team cannot operate within budget.

## 15. Non-Functional Requirements Are Not Automatically Nice-to-Haves

Many teams treat only "business functions" as mandatory, while viewing latency, security, and recovery as optional. That classification is wrong.

An Create-Order API might work in a demo yet be unshippable if it:

- Fails committed data durability.
- Does not encrypt connections to the source.
- Cannot isolate tenants.
- Cannot restore upon region loss.
- Exceeds the payment provider's timeout at p99.
- Cannot maintain service when a node dies per SLO.

An NFR can be a **hard gate**, depending on consequences and commitments.

## 16. Security and Tenant Isolation Are Usually Gates

In multi-tenant SaaS:

```text
Trusted identity
  -> Active tenant membership
  -> Tenant-scoped key/query
  -> Authorization at data access boundary
```

Capabilities to verify:

- Authentication/TLS supported in the deployment.
- DB principals/service accounts appropriately scoped.
- Tenant keys/queries do not trust raw client-supplied IDs.
- Row/document-level rules enforced where they actually execute.
- Backups/exports/logs do not leak cross-tenant data.
- Quotas or namespace-based "multi-tenancy" do not replace authorization.
- Sensitive access audits can produce evidence.

Native row-level security can be a plus, yet the **mandatory outcome** is that data boundaries are protected, even if the application/architecture enforces part of it.

## 17. Data Residency and Legal: Never Guess

Questions:

- What kind of data, belonging to whom?
- Which countries/regions and contracts apply?
- Must primary data, replicas, backups, and logs stay in the same region?
- Are there constraints on KMS keys and support access?
- Are there deletion/retention/legal hold requirements?
- Does the vendor have suitable attestations and a DPA?

A product supporting region A that **automatically backs up to region B** can violate constraints if prohibited by contract. Check the scope of every copy, not just the primary database.

### 17.1. Do Not Call "Has Certifications" Sufficient

A security certificate is one piece of evidence; it does not prove your workload is configured properly or your deployment meets every clause.

## 18. Consistency: Define by Invariants

Saying "we need strong consistency" is usually not enough to pick a database.

Define:

- Read-your-writes for which flows?
- Are monotonic reads mandatory?
- Do you need linearizable read-modify-write on a single item?
- Do you need multi-document transactions/serializability?
- Is Search allowed to be stale by a few seconds?
- Do you need cross-region atomic writes or eventual reconciliation?

Example:

```text
Order creation:
  Must: unique operation ID, no duplicate business effect.

Search index:
  Should: after source commit, Search converges <= 5s.

Recommendations:
  Could: instantaneous result updates.
```

A system can apply multiple consistency policies rather than forcing every query to the strongest level.

## 19. Durability: "No Data Loss" Must State the Fault Model

Vague requirement:

> "Do not lose data when a server fails."

Testable version:

```text
For writes ACKed under durability class D,
when one data node stops abruptly,
after failover/restore no operation ID
in the protected ACKed set may be missing.
```

Must document:

- Write concern/consistency level.
- Journal/flush/log semantics.
- Replication placement.
- Fault domain: process, disk, zone, region.
- Whether RPO allows partial data loss.
- How UNKNOWN outcomes are resolved.

**Having a replica or a backup does not guarantee zero data loss.** Evidence lies in configuration, protocol, and fault tests.

## 20. Availability: Not Just a Number of "Nines"

A requirement:

```text
99.95% availability
```

leaves unspecified:

- Which API?
- Regional or global?
- Measured by successful requests, endpoint alive, or successful business transactions?
- Are quota 429 errors counted?
- Are there maintenance windows?
- Does tail latency count as failure?
- When a node is lost, how quickly does the app recover?

If a system must return a ticket booking result in 300 ms, an API returning HTTP 200 after 30 seconds is useless. Write a *good-event SLO*:

```text
An eligible create-order intent completes
correctly within deadline X.
```

## 21. RPO and RTO: Must Be Tested with Real Restores

**RPO:** acceptable data loss after an incident.

**RTO:** time to return to a defined service state.

A cloud service having a backup button in its console does not prove the application can restore within RTO.

Test:

1. Choose a backup/PITR recovery point.
2. Provision an isolated environment.
3. Restore data, schema, metadata, permissions, and decryption keys.
4. Connect the Java service.
5. Reconcile Order/Customer/Payment IDs.
6. Rebuild Search/cache/CDC from the source.
7. Measure actual elapsed time and recovery-point age.

An option that cannot restore by the deadline is a **FAIL** if it is a Must, regardless of how fast it creates snapshots.

## 22. Query Patterns Must Be Listed Before Picking a Product

An access pattern matrix:

| Query ID | Pattern | Input | Output | Load |
| --- | --- | --- | --- | --- |
| Q1 | Get Order | tenantId, orderId | 1 Order | 3,000 QPS |
| Q2 | Recent Orders | tenantId, status, cursor | 50 Orders | 500 QPS |
| Q3 | Find by Customer | tenantId, customerId | Page | 150 QPS |
| Q4 | Daily Revenue | tenantId, date range | Aggregate | 30 QPS |
| Q5 | Product full-text search | tenantId, text | Ranked results | 80 QPS |
| Q6 | Export year history | tenantId, year | Async file | 10 jobs/day |

Illustrative numbers. Must be validated with real data, tenant distribution, and criticality.

### 22.1. Do Not Pick "Fast Reads" Before Knowing What Is Read

A key–value store may excel at Q1 yet be unsuitable for Q5 without building a separate search index. A search engine is strong at Q5 yet should not by default serve as the source of truth for Q1 transactions.

## 23. Query Capability: Must at Use-Case Level, Could at API Level

Example:

> "Must search products by text, filter by tenant and availability, and sort by relevance."

That can be a Must if Search is a core feature.

However, **native full-text querying inside the primary database** may only be a Could. You can pair a source database with a separate search service if:

- Synchronization lag is acceptable.
- CDC/outbox is reliable.
- A rebuild process exists.
- Operating two systems fits the budget.
- Tenant filters are enforced on both sides.

### 23.1. Do Not Price a Two-Product Solution as One

If OpenSearch/Elasticsearch is required, add index storage, ingest, replicas, CDC, backup/rebuild, and on-call. Do not score only the source database.

## 24. Data Modeling Can Determine Whether Requirements Are Met

NoSQL stores typically optimize for access patterns:

```text
Key-value:        key -> value
Document:         document + indexes/queries
Wide-column:      partition key + clustering/order
Graph:            nodes/edges/traversals
Search engine:    inverted/vector indexing & relevance
```

An **ill-fitting** data model can cause core queries to miss p99 even if the product supports them in theory.

For instance, in Cassandra, querying by partition/clustering keys is typically the intended path; arbitrary filtering across all data does not automatically become an efficient feature. In MongoDB, index/shard keys determine scans and targeting. In DynamoDB, key schemas and GSIs determine viable `Query` patterns.

### 24.1. Prove the Model, Not Just the API

The PoC must load data with realistic distributions, build real indexes, run exact queries, and observe cost, hot partitions, pagination, and shards touched.

## 25. Is Development Time a Must?

Yes, if there is a defined external deadline:

```text
Must: ship MVP in 12 weeks
with 2 Java engineers and no dedicated DBA.
```

In this situation, a product requiring months to master cluster operations may be eliminated despite a high technical ceiling.

However, **"easy to code"** is insufficient. Measure:

- Time from bootstrap to a production-like endpoint.
- Time to write the 6 core queries.
- Time to implement AuthZ/TLS/observability.
- Time to execute backup/restore.
- Number of components you must build yourself.
- Bus-factor risk on a single specialist.

A managed service may reduce operations yet increase lock-in or cost; evaluate both.

## 26. Java SDK Is a Gate When Compatibility Cannot Change

Example current stack:

```text
Java 21
Spring Boot
Containerized deployment
TLS + identity-based auth
Tracing via OpenTelemetry
```

Check:

- Does the official driver/SDK support Java 21 and the server/API version?
- Do sync/async/reactive APIs match the threading model?
- TLS, certificate validation, credential rotation?
- Topology discovery/failover?
- Timeouts/retries/idempotency?
- Connection pool/in-flight limits?
- Serialization and schema evolution?
- Dependency compatibility, BOM, transitive conflicts?
- Observability hooks?
- Deployment support/maintenance lifecycle?

**Official support** can be a Must if the enterprise rejects unsupported runtimes. An SDK with a fluent API is a convenience once all other conditions are met.

## 27. Frameworks Must Not Mask Product Limits

A Spring Data repository can make CRUD feel similar across multiple databases. Yet:

- Transaction scopes differ.
- Delete/TTL semantics differ.
- Upsert/conditional write semantics differ.
- Query/index capabilities differ.
- Consistency and retry defaults differ.
- A reactive wrapper does not magically make a database engine non-blocking.
- ORM/ODM does not automatically prevent hot partitions or cross-tenant access.

If the Must is an **atomic conditional update** on a business aggregate, inspect actual commands and run concurrency tests; seeing a `@Transactional` annotation is not enough.

## 28. Operations: Managed vs Self-Hosted Can Flip the Decision

Compare two options:

```text
A. Self-managed cluster with replication, upgrades, backups.
B. Managed database with operation-level guarantees and service limits.
```

Needs must cover:

- Who patches CVEs?
- Who verifies backups/PITR and restores?
- Who handles incident on-call?
- Is there automatic failover?
- Can one tenant's blast radius be contained?
- Do upgrades cause downtime?
- Does support escalation cover on-call hours?
- Are metrics and audits sufficient?
- Which responsibilities does the vendor disclaim?

### 28.1. "Managed" Does Not Mean "Zero Operations"

The application still owns schemas, indexes, queries, credentials, data correctness, restore drills, budgets, and client retry semantics. Do not automatically mark `PASS` across operations just because you bought a managed service.

## 29. Cost Is a Hard Gate When Exceeding Budget

Do not look solely at per-GB or instance pricing.

A TCO model:

\[
TCO =
C_{\text{compute}} +
C_{\text{storage}} +
C_{\text{I/O}} +
C_{\text{replication}} +
C_{\text{network}} +
C_{\text{backup}} +
C_{\text{operations}} +
C_{\text{support}} +
C_{\text{migration}}
\]

Add headroom for peak, growth, recovery, egress, secondary indexes, logs, and data transfer.

### 29.1. A "Cheap" Query May Pay Elsewhere

- Denormalizing for fast reads can increase storage and write volume.
- Strong quorums can increase latency/cost.
- External search indexes add CDC and rebuild costs.
- Multi-region replication incurs egress and conflict handling.
- Managed options reduce on-call yet bill per operation.

### 29.2. Do Not Use Single-Point Estimates

Report **base, peak, growth, and failure-mode** with assumptions. A product cheap at 100 GB may not be cheap at 10 TB with 10 GSIs and cross-region backups.

## 30. Scalability: Convenience Feature or Essential Condition?

"Supports horizontal scaling" can be pure marketing if the workload does not need it.

Write instead:

```text
Within 24 months:
  data grows from 300 GB to 8 TB
  peak point reads 12,000 QPS
  writes 2,000 QPS
  top 1% tenants account for 45% of traffic
  read p99 stays under SLO
  zero unpermitted downtime during scaling
```

If these are committed, validated requirements, the scaling strategy is a Must.

### 30.1. Do Not Confuse Total Throughput with Hot-Key Limits

Adding nodes does not automatically raise throughput for a single hot partition key. The PoC must generate skewed distributions, not only uniform keys.

### 30.2. Do Not Require "Infinite Scale"

No product has infinite resources. Set a reasonable capacity envelope and verify scaling up/down within that range.

## 31. Complexity Also Has a Budget

A stitched-together solution:

```text
Primary NoSQL
  + Search engine
  + Redis cache
  + Kafka outbox
  + Reconciliation service
  + Distributed locks
```

may offer many features yet multiplies failure points and expertise demands.

Answer:

- How many teams share ownership?
- Is there cross-system rollback/restore?
- How do we detect data drift?
- Is on-call capable of handling it?
- Does the SLO have headroom for extra network hops?
- Can we reduce components while still meeting Musts?

**A convenience feature is not worth adding a third database if operational risk outweighs its benefit.**

## 32. Vendor Lock-In: Separate Current Risk from Future Possibility

A service with a proprietary API can be a sensible choice if it cuts operations and fits the workload. Lock-in should only be a **hard gate** when concrete constraints exist:

- Contracts mandate multi-cloud deployment.
- Legal rules forbid using that provider.
- A verifiable exit deadline exists.
- Data volume is too large for export/migration to meet recovery contracts.
- Licensing/support policy is prohibited in the environment.

Without hard constraints, lock-in is typically a **Should/risk score**; assess exit cost via an export/import PoC on realistic data rather than scoring by gut feel.

## 33. Roadmap Features Do Not Count as PASS

During a demo, a vendor says:

> "Next quarter we will support cross-region transactional writes."

If this is a Must for the current release, a capability that is **not yet available or supported in the target deployment** cannot be marked PASS.

Proper status:

```text
FAIL for present release
or
UNKNOWN pending verified release/support
```

Only accept plans relying on future features if the sponsor formally defers scope/deadline and documents the risk; never turn promises into shipped capabilities.

## 34. Evidence Policy: Docs, PoC, Production References

A reference hierarchy of evidence:

| Evidence | Which Question Does It Answer Well? | Limitation |
| --- | --- | --- |
| Product page | Is the feature advertised? | Often omits conditions |
| API/version docs | Which modes are officially supported? | Does not prove performance |
| Support statement | Is runtime/deployment supported? | Has terms/limits |
| PoC with representative data | Do queries and APIs work? | Short test window |
| Load/fault/restore test | Do SLO/durability/recovery hold in lab? | Does not capture all prod failures |
| Production telemetry/canary | How does it perform at current scale? | Hard to extrapolate to future scale |

Do not score based solely on customer logos or vendor benchmarks from dissimilar workloads.

### 34.1. Record Evidence Date and Versions

```text
Product version
SDK version
Managed tier/region
Date evidence collected
Feature flag/preview status
```

NoSQL engines and managed offerings evolve rapidly; a feature in self-hosted editions may not exist in the tier/region you purchase.

## 35. PoC: Test the Hardest Musts First

Effective test order:

1. Ability to execute core access patterns.
2. Tenant isolation and AuthZ path.
3. Conditional writes/transactions and concurrency.
4. Failover/durability under the locked fault model.
5. Backup/restore against RPO/RTO.
6. p99 latency under load and skew.
7. Compatibility across Java + driver + deployment.
8. Cost from resource metering.
9. Only then test console, dashboards, and SDK convenience.

A PoC showing only happy-path CRUD is insufficient to approve a source of truth holding sensitive data.

## 36. A PoC Can Fail Due to Flawed Test Design

Common distortions:

- Test data has 10,000 records while production has 100 million.
- All tenants are uniform in size, whereas reality is heavily skewed.
- Warm cache only and measuring only p50.
- Missing production-like indexes.
- Disabling TLS, auth, or journaling for the benchmark.
- Single-node instead of a cluster.
- No retries/timeouts or node-loss testing.
- Counting successful QPS while ignoring offered/rejected requests.
- Measuring aggregate p99 while hiding starving small tenants.
- Comparing provisioned capacity on one system against on-demand defaults on another.
- Reading an eventual replica while asserting linearizable reads.

A PoC must keep **identical business conditions and guarantees** when comparing options.

## 37. Two-Stage Decision Matrix

```mermaid
flowchart TD
    A["Define use case and data correctness"] --> B["Classify Must/Should/Could"]
    B --> C["Write verifiable criteria and owners"]
    C --> D["Collect versioned evidence"]
    D --> E{"All Musts PASS?"}
    E -->|FAIL| F["Reject or perform verified architecture change"]
    E -->|UNKNOWN| G["Test further; do not rush approval"]
    E -->|PASS| H["Score Should/Could and TCO/risk"]
    H --> I["Canary PoC, ADR, and approval"]
```

Thus, convenience features only differentiate among **eligible** options. Never use scores to blur non-negotiable data conditions.

## 38. Scoring After Hard Gates

For relative-benefit criteria \(c_1,\ldots,c_k\), assign weights \(w_i\) and scores \(s_i\):

\[
Score(x) = \frac{\sum_{i=1}^{k} w_i\,s_i(x)}{\sum_{i=1}^{k} w_i}
\]

Example using a 1–5 scale only for options that **passed the gates**:

| Post-Gate Criterion | Weight | Option A | Option B |
| --- | ---: | ---: | ---: |
| Operational simplicity | 5 | 5 | 3 |
| Java docs/SDK | 4 | 4 | 5 |
| 3-year cost forecast | 5 | 3 | 4 |
| Integration with existing tools | 3 | 4 | 3 |
| Extra search convenience | 1 | 5 | 2 |

Example:

\[
Score(A)=\frac{5\times5+4\times4+5\times3+3\times4+1\times5}{18}
=\frac{73}{18}\approx4.06
\]

\[
Score(B)=\frac{5\times3+4\times5+5\times4+3\times3+1\times2}{18}
=\frac{66}{18}\approx3.67
\]

**Never use a 4.06 score to rescue Option A if it FAILS a Must.**

### 38.1. Weights Must Have Rationale

Small ops team → higher operational weight. Search-first product → higher search relevance weight. Discuss weights before viewing candidate names to curb bias.

## 39. Avoid Double-Counting Criteria

A sheet with multiple items:

```text
Easy scaling
High throughput
Good latency
Handles large dataset
```

may actually reflect a single performance dimension. Giving four separate weights without distinct definitions counts performance four times and drowns out other criteria.

### 39.1. How to Reduce Overlap

Group them:

```text
Performance at target workload
  - p99
  - throughput headroom
  - growth capacity

Operational fitness
  - maintenance
  - restore drill
  - observability
```

You can use subcriteria to score a group, documenting the aggregation rule explicitly.

## 40. Unknowns Should Not Receive an Average Score

A cell lacking evidence for restore capability cannot be filled with `3/5` just to complete the table.

Statuses should be:

```text
PASS   Evidence meets acceptance threshold
FAIL   Evidence violates threshold
UNKNOWN Insufficient evidence
N/A    Not required for this use case
```

**`N/A` differs from `UNKNOWN`.** Graph traversals may be `N/A` for an Order KV store, whereas untested durability is `UNKNOWN`, not unneeded.

## 41. When Should a Must Be Accepted via Mitigation?

Example:

```text
MUST: Search results reflect committed Orders within 10 s.
```

The primary DB lacks full-text search, yet an architecture with an outbox and search index can meet the SLO.

To mark `PASS with approved mitigation`, require:

1. Data-flow and ownership diagram.
2. Dedupe/event ordering.
3. Sync lag under load.
4. Failover/replay test.
5. Rebuild/reconciliation workflow.
6. Cost/security/tenant filtering.
7. Accountable owner.
8. Measured results within threshold.

Never downgrade a Must to a Could just because a preferred option lacks a native feature.

## 42. When a Must Is Not Actually Needed

Initial requirement:

> "Must support multi-region active–active synchronous writes."

Yet analysis reveals:

- 98% of users are in one region.
- Acceptable RTO is 2 hours.
- Acceptable RPO is 15 minutes.
- There is no concurrent multi-region write use case.
- Synchronous multi-region cost exceeds budget.

You may **propose** revising the requirement to a single regional source of truth with DR/PITR meeting RPO/RTO, but the owner must decide and record it in the ADR. Do not let engineers quietly lower requirements and declare an option compliant.

## 43. Example 1: Order & Inventory as Primary Source of Truth

Core requirements:

```text
Create Order once per operation ID
Reserve stock non-negative
Read by tenant+order ID
Reconcile data on retry after timeout
Tenant isolation
Tested backup/restore
```

**Must:**

- Atomic/conditional writes sufficient to protect aggregate invariants.
- Durable write semantics matching SLA.
- Tenant-safe keys/AuthZ.
- Query patterns proven under realistic load.
- Restore and handling of unknown outcomes.

**Could:**

- Console allowing GUI document edits.
- Native map-reduce.
- Search autocomplete.
- Reactive query builder.

A key–value or document store may fit if the model satisfies the Musts; there is no reason to pick a graph database merely for strong traversal support.

## 44. Example 2: Session Cache for a Java Web Application

Needs:

```text
GET session by opaque ID
SET/renew session
TTL/expiration
Rebuild/re-auth on cache loss
No cross-user session leakage
```

Possible **Musts**:

- Lookup speed meeting SLO.
- Expiration semantics fitting sessions.
- Access/security/namespace isolation.
- Fallback when cache is lost.
- Bounded memory/eviction and capacity.

**Not necessarily Musts:**

- Multi-document ACID transactions.
- SQL-style joins.
- Global cross-region serializable writes.
- Multi-week PITR if not storing source data.

Redis or a managed key–value service may be worth testing; still verify TTL on write, persistence/failover expectations, and actual rate/cost limits.

## 45. Example 3: Product Search

Needs:

```text
Full-text relevance
Filter tenant, category, stock availability
Autocomplete
Language analyzers
Near-real-time updates
```

**Must:**

- Relevance quality on a representative query suite.
- Non-bypassable tenant filtering.
- Search p99/throughput under load.
- Result freshness within threshold.
- Rebuild mechanism from authoritative source.

**Could:**

- Native OLTP transactions.
- Full replacement for the source database.
- Every real-time aggregation.
- Vector search if users do not yet need semantic search.

Elasticsearch/OpenSearch may be a candidate for the search index, yet should not by default replace the Order source.

## 46. Example 4: Graph and User Journeys

A fraud detection system needs to query:

```text
User -> Device -> PaymentMethod -> Users
within 2-4 hops
```

This can be a Must if fraud scoring relies on multi-hop link traversal with tight p99.

Native graph traversals are **one way** to satisfy it. A document/relational system with precomputed relationships may also suffice if data and freshness allow; run a PoC rather than eliminating or picking by model name.

### 46.1. Do Not Assume GraphDB Is Better for Every Query

A graph engine may excel at relationship traversals while being suboptimal for point lookups or time-series aggregations. Factor the full workload mix into the decision.

## 47. Example 5: Time-Series Telemetry

Needs:

```text
High write ingestion
Query by device/time range
Retention 30 days
Rollup hourly
Late-arriving events
```

Possible Musts:

- Sustained ingest and burst headroom.
- Range queries by device/time.
- Policy-compliant TTL/retention.
- Data loss not exceeding defined RPO.
- Predictable cost footprint.
- Out-of-order event handling.

A native time-series feature can be convenient, yet the same can be achieved with wide-column/tables partitioned by time buckets. Watch partition growth, compaction, and cardinality.

## 48. Example 6: Multi-Tenant SaaS with Large Tenants

Requirements:

```text
Tenant A cannot read Tenant B.
Top tenant drives 20% of total QPS.
Data per tenant can vary by 1000x.
One tenant running a report must not push another tenant's point lookups past SLO.
```

**Must:**

- AuthZ tenant isolation.
- Query/schema/sharding avoiding unrecoverable hotspots.
- Appropriate rate/concurrency budgets or resource isolation.
- Observability and incident controls for noisy neighbors.

**Could:**

- A pretty per-tenant dashboard.
- Auto-generated admin console.
- One-click new namespace creation.

A product supporting namespace "multi-tenancy" does not prove **performance isolation**. Load-test with tenant skew and resource limits.

## 49. Quick Overview of NoSQL Families

| Family / Illustrative Product | Often Worth Testing For | Must Questions to Verify |
| --- | --- | --- |
| MongoDB/document | Flexible documents, indexes, aggregation | Transaction scope, shard targeting, write concern |
| Cassandra/wide-column | Partition-oriented access, write scale | Query model, CL, tombstones, repair/ops |
| Redis/key–value | Low-latency key access, TTL, data structures | Durability, memory/eviction, failover/TTL |
| DynamoDB/managed KV | Managed scaling, key/GSI access | Hot-key capacity, conditions, cost/PITR |
| Elasticsearch/OpenSearch | Full-text/search aggregations | Source-of-truth role, search freshness, shard costs |
| Neo4j/graph | Relationship traversals | Graph workload p99, operations/cluster semantics |
| Couchbase/document+KV | KV/document access, query/services | Durability, index consistency, operational mode |

This table is **not a ranking** and does not mean every feature exists in every version, tier, or deployment. Read official docs and verify capabilities in practice.

## 50. Do Not Confuse "Has Many Features" with "Fits Workload"

A system might support:

```text
SQL-like querying
Full-text search
Vector indexes
Graph-style querying
Transactions
TTL
Cross-region replication
```

Yet if the workload is just `GET key` and `SET key` with TTL, those extras can bring:

- Higher cost.
- Heavier administration.
- More indexes and maintenance.
- More complex access control.
- Unnecessary upgrade risk.

**Fit-for-purpose** matters more than checkboxes ticked in a feature matrix.

## 51. "Free Features" Are Rarely Free

Examples:

- **TTL:** can create delete/tombstone/compaction pressure; does not mean instant byte reclamation.
- **Global replication:** incurs egress, storage, and conflict resolution.
- **Search indexes:** increase write amplification and index storage.
- **Transactions:** carry latency/throughput constraints.
- **Backups:** cost retention, copies, restores, KMS, and network.
- **Auto-scaling:** has ramp-up behavior and quota/cost controls.
- **Reactive SDK:** requires managing backpressure and resource lifecycles.
- **Integrated analytics:** can contend with OLTP for CPU/IO.

Evaluate convenience by **net benefit** after costs, not mere existence.

## 52. Security/Compliance Can Constrain an Attractive Feature

A product offers a very convenient cloud console for browsing data, yet the organization mandates:

```text
Operators must not read plaintext PII.
Data must not be exported to other regions.
All access must be audited.
```

If the console or managed support path cannot be configured to satisfy those rules, the convenience feature becomes a **risk**, not a plus.

Evaluate both failure modes and the blast radius of any proposed convenience.

## 53. The Unit of Comparison Is the Complete Solution, Not a Bare Engine

Option A:

```text
MongoDB + Redis + Kafka + Search + custom reconciliation
```

Option B:

```text
Managed key–value + separate report store
```

When comparing capabilities, count the **entire architecture** for each option:

- Source/derived roles.
- Backfill/catch-up.
- Security/IAM/KMS.
- Observability.
- Backup/restore.
- Java SDK integration.
- Cost/support.
- Incident ownership.

Comparing "database A has full-text" against "database B doesn't" while forgetting B can pair with the organization's existing search service produces an unfair decision.

## 54. Managing Assumptions and Re-evaluation Signals

A good ADR does not pretend to know the future with certainty:

```text
Assumption A1:
  No ad-hoc analytics needed for 12 months.

Trigger:
  > 3 approved analytics use cases
  or ETL cost exceeds threshold.

Review:
  Design a dedicated read model/analytics store.
```

Other assumptions:

- Data growth.
- Tenant distribution.
- Region compliance.
- Team size/on-call.
- Contract/vendor pricing.
- Java runtime.
- Managed tier availability.

When assumptions change, **revisit the decision** rather than treating the chosen database as eternal truth.

## 55. Do Not Pick Immediately If Requirements Are Still Unclear

A team only knows:

> "We have big data and need NoSQL for AI."

At this point, unknowns may include:

- Is the data documents, embeddings, events, or a graph?
- Concrete query patterns?
- Frequent updates?
- User/tenant counts and SLOs?
- Accuracy and durability?
- Access controls and data constraints?
- Budget/scale horizon?

The sensible choice may be to **defer approval**, build a small prototype to clarify needs, and keep a compatibility boundary. Not picking a product immediately is a responsible engineering decision when hard gates are undefined.

## 56. When Keeping a Relational Database Makes Sense

The word "NoSQL" is not a business requirement.

If the workload needs:

- Heavy joins and flexible queries.
- Complex multi-table constraints.
- Broad transactions.
- Stable structured data.
- A team that already operates RDBMS very well.
- Size/load still meeting SLOs.

then PostgreSQL or an appropriate relational system may be a stronger baseline than adding a NoSQL store.

**Deciding "NoSQL is not needed" is still a valid evaluation outcome** if it satisfies Musts with lower cost and risk.

## 57. Risk-Ordered Proof of Concept

Order by risk, not by convenience checklist:

| Risk | Impact | Priority Test |
| --- | --- | --- |
| Wrong tenant | Critical | Negative AuthZ/record query test |
| Double charge | Critical | Concurrent create + timeout retry |
| Lost ACKed write | Critical | Failure and durability test |
| Unable to restore | Critical | Isolated restore drill |
| Hot partition | High | Skewed load test |
| p99 spike on node loss | High | N−1 load test |
| Console lacks charts | Low | Usability evaluation |
| Awkward fluent API | Low | Developer feedback |
| No vector search yet | Product-dependent | Demand validation first |

Do not spend most of the PoC budget demoing easy highlights while critical criteria remain unverified.

## 58. Designing Tests to Differentiate Products, Not Advertise Them

A query evaluation harness:

```text
Inputs:
  Dataset size and distribution
  Query templates and frequencies
  Read/write consistency and durability
  Tenants, hot keys, skew
  Runtime and network topology

Recorded:
  Offered attempts
  Completed good requests
  p50/p95/p99 and error/timeout rate
  Database CPU/IO/network and throttle
  Cost units and index/replication overhead
  Failover and recovery timeline
  Data invariants
```

Configure each candidate optimally for the workload **while keeping the same result contract**. Do not force a Cassandra table into anti-schema queries just because MongoDB allows ad-hoc filters; instead give each candidate a chance to design an equivalent data model achieving the same business outcome.

## 59. Java: Representing Requirements and Evidence as Data

A team can manage the rubric using records:

```java
enum Priority {
    MUST, SHOULD, COULD
}

enum EvidenceStatus {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}

record Requirement(
    String id,
    String description,
    Priority priority,
    int weight
) {}

record Evidence(
    String candidateId,
    String requirementId,
    EvidenceStatus status,
    int convenienceScore,
    String reference
) {}
```

When evaluating, **do not use a Must's `convenienceScore` to decide eligibility**. A Must is gated by evidence status.

## 60. Java: Checking Hard Gates Before Scoring

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public final class CandidateEvaluator {

    public record Decision(
        boolean eligible,
        Set<String> missingOrFailedMusts,
        double weightedScore
    ) {}

    public static Decision evaluate(
            List<Requirement> requirements,
            Map<String, Evidence> byRequirementId) {

        Set<String> unprovenMusts = requirements.stream()
            .filter(r -> r.priority() == Priority.MUST)
            .filter(r -> {
                Evidence e = byRequirementId.get(r.id());
                return e == null
                    || e.status() != EvidenceStatus.PASS;
            })
            .map(Requirement::id)
            .collect(Collectors.toSet());

        if (!unprovenMusts.isEmpty()) {
            return new Decision(false, unprovenMusts, 0.0);
        }

        double weighted = 0.0;
        int totalWeight = 0;

        for (Requirement r : requirements) {
            if (r.priority() == Priority.MUST) continue;

            Evidence e = byRequirementId.get(r.id());
            if (e == null
                    || e.status() == EvidenceStatus.UNKNOWN
                    || e.status() == EvidenceStatus.NOT_APPLICABLE) {
                continue;
            }

            // Score only evidence with verified status;
            // an unmet criterion may receive 0 per policy.
            int score = e.status() == EvidenceStatus.PASS
                ? e.convenienceScore()
                : 0;

            weighted += r.weight() * score;
            totalWeight += r.weight();
        }

        return new Decision(
            true,
            Set.of(),
            totalWeight == 0 ? 0.0 : weighted / totalWeight
        );
    }
}
```

This example illustrates **gate-before-score**, not a full approval workflow:

- `EvidenceStatus.PASS` for a Must must be verified from tests/docs, not toggled arbitrarily by a user.
- `weight` must be positive, and `score` within the published scale.
- Missing evidence on Should/Could may warrant a penalty or review rather than always dropping from the denominator (which introduces bias); skipping it here is purely illustrative.
- `NOT_APPLICABLE` on a Must is normally valid only if the owner adjusted the requirement scope.
- Each candidate needs separate evaluation and provenance/evidence timestamps.

## 61. Java: Unit Testing the Non-Compensable Hard Gate Rule

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;

class CandidateEvaluatorTest {

    @Test
    void mustFailureCannotBeOffsetByNiceFeatures() {
        var requirements = List.of(
            new Requirement(
                "NO_CROSS_TENANT_LEAK",
                "Tenant isolation",
                Priority.MUST,
                0),
            new Requirement(
                "ADMIN_UI",
                "Convenient console",
                Priority.COULD,
                10)
        );

        var evidence = Map.of(
            "NO_CROSS_TENANT_LEAK",
            new Evidence("A", "NO_CROSS_TENANT_LEAK",
                EvidenceStatus.FAIL, 0, "authz-test"),
            "ADMIN_UI",
            new Evidence("A", "ADMIN_UI",
                EvidenceStatus.PASS, 5, "demo")
        );

        var decision = CandidateEvaluator.evaluate(
            requirements, evidence);

        assertFalse(decision.eligible());
        assertTrue(decision.missingOrFailedMusts()
            .contains("NO_CROSS_TENANT_LEAK"));
    }

    @Test
    void missingMustEvidenceIsNotPass() {
        var requirements = List.of(
            new Requirement("RESTORE", "Restore works",
                Priority.MUST, 0));

        var decision = CandidateEvaluator.evaluate(
            requirements, Map.of());

        assertFalse(decision.eligible());
    }
}
```

In a real Java project, the `enum`, `record`, and `CandidateEvaluator` belong in source files/packages following project conventions. This illustrates decision logic, not a DB driver test.

## 62. Scoring Must Include Evidence Confidence

Two options both scoring 4/5 on operational simplicity may differ:

```text
A: 4/5 from a vendor demo
B: 4/5 from the ops team's restore drill
```

Store two separate fields:

```text
Benefit score: 1..5
Evidence confidence: low / medium / high
```

Or use a risk register:

```text
Feature
Confidence
Evidence date/version
Owner
Remaining unknowns
Next experiment
```

A complex formula is not required; what matters is **not interpreting a subjective score as engineering certainty**.

## 63. Use Sensitivity Analysis Instead of a Static Scorecard

A solid decision should ask:

- If cloud pricing rises 30%, which option stays viable?
- If read QPS increases 10×, does the outcome flip?
- If the top tenant is 100× the median, where are the hotspots?
- If ops headcount drops by one person, is self-managed still viable?
- If a new region is needed, what happens to data residency/latency?
- If a restore drill takes twice as long, is RTO breached?

An option that wins by a thin margin and flips under minor changes is risky. Document **sensitivity** and revisit triggers in the ADR.

## 64. Decision Record: A Template for the Team

```markdown
# ADR: Select Data Store for Order Service

## Context
- Business workflow:
- Data ownership/source of truth:
- Expected growth and tenant distribution:
- Java/runtime/deployment:
- Decision deadline:

## Must-have gates
| ID | Acceptance criteria | Owner | Evidence | Candidate A | Candidate B |
| --- | --- | --- | --- | --- | --- |

## Candidate designs
- A: data model, indexes, consistency, operations, restore
- B: data model, indexes, consistency, operations, restore
- Baseline: RDBMS or existing platform, if relevant

## Results
- Gate outcome:
- POC workload and version:
- p95/p99, errors, throughput:
- Durability and fault results:
- Restore drill:
- Security and compliance:
- TCO base/peak/growth:
- Should/Could scoring:

## Decision
- Chosen architecture and scope:
- Why alternatives were rejected:
- Accepted risks:
- Mitigations and owners:
- Assumptions:
- Review triggers:
- Rollback/exit strategy:
```

An ADR should never merely say "chose X because it's popular." It must let a newcomer read it and understand why Musts passed or failed.

## 65. A Non-Obvious Decision Example

Suppose two options both pass the gates:

**Option A:** Great admin dashboard, integrated Search and vector index; yet the team must operate an extra complex distributed service.

**Option B:** Fewer features, only key lookups and limited queries; yet offers managed operations, suitable backup/restore workflows, predictable cost, and a supported Java SDK.

If the use case is a **session store**, B may win even though A has "more features".

If the use case is **search-first product discovery**, A may win because search relevance, faceting, and freshness are Musts.

**There is no universal winner for every workload.**

## 66. Anti-Patterns When Classifying Requirements

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling every opinion a Must | No candidate passes | Attach business consequence/owner |
| Prioritizing shiny new features | Unrelated to workload | Use-case-first scoring |
| Picking vendor first, writing gates later | Confirmation bias | Lock rubric before shortlist |
| "Has transaction API" = business-correct | Scope/isolation unknown | Concurrency/invariant test |
| "Has replicas" = no lost ACKs | Durability depends on config | Test write concern/fault model |
| "Managed" = zero operations | Shared responsibility | Restore/ops rehearsal |
| "NoSQL" = mandatory because JSON | Confuses requirement and solution | Compare RDBMS/JSON too |
| "Supports scale" = infinite | Hot keys, quotas, data skew | Capacity envelope test |
| Native full-text always a Must | Separate search index works | Evaluate whole solution |
| Native feature exists = enough | May lack in region/tier | Version/deployment verification |
| Roadmap promise = PASS | No support contract yet | FAIL/UNKNOWN until evidenced |
| High score offsets security fail | Flawed logic | Hard gates before scoring |
| Skipping score because `UNKNOWN` | Hides missing evidence | PoC/conditional hold |
| Assigning numeric scores to Musts | Dilutes elimination rules | Pass/Fail/Unknown |
| Measuring only happy-path p50 | Ignores tail and failures | p99 + N−1/fault tests |
| Testing with 100 records | Misses skew/hotspots | Representative data |
| Benchmarking with TLS/journal off | Differs from prod contract | Same guarantees |
| Pricing only instances | Misses egress/backup/ops | Full TCO |
| Using feature count as score | Not all features carry equal value | Weighted outcomes |
| Scoring 5 overlapping criteria | Double-counting | Grouped criteria |
| No owner approving Must reduction | Silently lowers commitments | Explicit change control |
| Cramming all systems into one DB | Wrong source/index boundaries | Source + derived architecture |
| Adding new system without on-call check | Expands failure surface | Complexity budget |
| Ignoring cross-tenant data in PoC | Security leak | Negative AuthZ tests |
| Not testing restore | Backups may be unusable | Restore drill |
| Not checking Java runtime SDK | Late integration failure | Compatibility gate |
| One score across all tenants | Hides noisy neighbors | Skew and tier SLOs |
| Not recording assumptions | Decision quickly goes stale | ADR with review triggers |
| Reluctant to conclude "not yet chosen" | Rushing under missing data | Evidence backlog |
| Using convenience as sole migration reason | High data risk | Business value vs migration cost |

## 67. Pre-Approval Checklist

- [ ] Business workflow and source-of-truth data described.
- [ ] Access patterns inventoried and prioritized.
- [ ] Data size, growth, skew, and peak load have clear sources.
- [ ] Must/Should/Could have owners and rationale.
- [ ] Each Must has verifiable PASS/FAIL/UNKNOWN criteria.
- [ ] System outcomes distinguished from native features.
- [ ] Tenant isolation/authorization tests executed.
- [ ] Atomicity/conditional write tests match invariants.
- [ ] Durability/read consistency/fault model fixed.
- [ ] p99 and good-event SLO tested on representative data.
- [ ] N−1 capacity or relevant failure modes tested.
- [ ] Backup/restore/PITR tested if primary data source.
- [ ] Data residency/compliance reviewed for applicable scope.
- [ ] Java/JDK/Spring/TLS/topology driver compatibility verified.
- [ ] Metrics, logs, tracing, and incident runbooks exist.
- [ ] TCO calculated for base/peak/growth/failure.
- [ ] Operations, support, migration, and exit costs included.
- [ ] Query capability verified against real data model/indexes.
- [ ] Hot partitions and noisy tenants tested.
- [ ] Roadmap/preview features not counted as supported PASS.
- [ ] Bonus points never offset a failed Must.
- [ ] Should/Could weighted without double-counting.
- [ ] Unknown evidence recorded, never auto-converted to PASS.
- [ ] Reproducible PoC/benchmarks documented.
- [ ] Compared against existing system/RDBMS baseline where relevant.
- [ ] Compensating controls proven with assigned owners.
- [ ] ADR, risk register, assumptions, and review triggers documented.
- [ ] Decision scoped to specific use cases.
- [ ] Rollout/canary/rollback or migration strategy defined.
- [ ] Authorized owners approved any Must changes.

## 68. Practice Exercises

### Exercise 1 — Classify Vague Statements

A stakeholder says: "The database must be modern, popular, and have a nice dashboard."

**Task:** Translate these three phrases into real needs or identify them as convenience preferences.

**Hint:** "Modern" is untestable; a dashboard is convenience if CLI/monitoring already meets SLOs.

### Exercise 2 — Payment Must

A charge workflow can be retried by clients after a timeout.

**Question:** Should we prioritize native vector search or idempotent payment intents?

**Hint:** Preventing double charges is a gate invariant; vector search is irrelevant.

### Exercise 3 — From API to Outcome

The team asks for "must have multi-document transactions."

**Task:** Ask three questions to identify which invariants truly require atomicity.

**Hint:** Data scope, eventual consistency tolerance, ability to consolidate into an aggregate.

### Exercise 4 — Translating a Performance Requirement

Statement: "The app reads really fast."

**Task:** Write a criterion specifying query shape, dataset, QPS, and p99.

**Hint:** Never just write "under 100 ms" without specifying load/consistency.

### Exercise 5 — UNKNOWN

Product A has backup documentation, yet the team has not tested restore.

**Question:** If RTO is a Must, how should it be marked?

**Hint:** UNKNOWN until sufficient gate evidence exists.

### Exercise 6 — High Score but Gate Fail

A scores 97/100 on convenience features yet lets Tenant A read Tenant B.

**Question:** Can A be selected?

**Hint:** No, security Must FAILS.

### Exercise 7 — Convenience Feature Becoming a Must

The team has only one operator and no night on-call shift.

**Question:** How might managed failover/support priority rise?

**Hint:** Depends on RTO/ops obligations; record owner and evidence.

### Exercise 8 — RPO

RPO is 5 minutes; backup finishes at 10:10 with recovery point 10:00; incident occurs at 10:20.

**Question:** Is the 5-minute RPO met without additional logs/PITR?

**Hint:** No, roughly 20 minutes gap from recovery point.

### Exercise 9 — Java SDK

An SDK has a great API yet is unsupported on the production JDK.

**Question:** Does convenience compensate for compatibility?

**Hint:** No, if runtime support is a Must.

### Exercise 10 — TTL Cache

The app uses Redis purely as a cache with another authoritative source.

**Question:** Is multi-week PITR mandatory?

**Hint:** Usually not if refill meets SLO/cost, though TTL/security still apply.

### Exercise 11 — Flexible Documents

An Order table has 10 field variants and is read by key.

**Question:** Does JSON automatically mandate a document DB?

**Hint:** No; data model and access patterns decide.

### Exercise 12 — Native Search

The primary DB lacks full-text, yet source→outbox→Search index meets freshness.

**Question:** Can it satisfy the system-level Must?

**Hint:** Yes, if the whole architecture passes tests and budget.

### Exercise 13 — Hot Key

A cluster benchmark reaches 50,000 uniform QPS, yet one tenant has an extremely hot key.

**Question:** Can we claim the performance gate passed?

**Hint:** Not yet; test skewed distributions.

### Exercise 14 — Scoring Fairness

"Good scaling", "high throughput", "good p99", and "handles big data" are scored separately.

**Question:** What is the risk?

**Hint:** Double-counting if distinct definitions are missing.

### Exercise 15 — Roadmap

A vendor promises an essential feature next quarter.

**Question:** Is this PASS or UNKNOWN/FAIL?

**Hint:** Not PASS for the current release if not yet supported.

### Exercise 16 — Transaction Marketing

An engine claims "ACID transactions".

**Task:** List four follow-up checks.

**Hint:** Scope, isolation, retry/commit timeout, performance/durability.

### Exercise 17 — Multi-Region

The system only needs 15-minute RPO and 2-hour RTO, yet a stakeholder demands synchronous active–active.

**Question:** What must happen before marking it Must?

**Hint:** Identify business consequences and the authorized requirement owner.

### Exercise 18 — Data Residency

Primary database sits in an allowed region while backups go to another region.

**Question:** If the contract prohibits out-of-region storage, is it PASS?

**Hint:** No; inspect replicas/backups/logs too.

### Exercise 19 — Cost

A quote includes only compute, omitting backups/egress/indexes/support.

**Question:** Is it sufficient for a TCO gate?

**Hint:** Not yet; add scenario costs.

### Exercise 20 — N−1

Healthy benchmark PASSES; losing one node causes p99 to exceed SLO by 10×.

**Question:** Does it meet the availability-under-fault Must?

**Hint:** No, if the contract includes N−1.

### Exercise 21 — RDBMS Baseline

An app has heavy joins, broad transactions, 200 GB of data, and PostgreSQL is running smoothly.

**Question:** Must it migrate to NoSQL for "scale"?

**Hint:** No; compare against the baseline by goals/cost.

### Exercise 22 — Unknown vs N/A

Graph traversal is unused in Order Service; restore has not been tested.

**Question:** How should both items be marked?

**Hint:** Graph N/A; restore UNKNOWN if it is a Must.

### Exercise 23 — Conditional Feature

A feature is only available on a managed tier costing 3× more.

**Question:** Can "engine supports it" be marked unconditional PASS?

**Hint:** No; consider the selected tier/region/price.

### Exercise 24 — Convenience Cost

Getting the nice console requires granting operators access to plaintext PII.

**Question:** Should console points be awarded?

**Hint:** Not before proving compliance with security policy.

### Exercise 25 — Proof of Concept

PoC uses 10k records while production has 100M records and top tenant drives 30% of traffic.

**Question:** Is the evidence strong?

**Hint:** Not yet for a production-scale gate.

### Exercise 26 — Workaround

Database A lacks native joins; the team proposes a materialized view.

**Task:** List five things to verify.

**Hint:** Freshness, CDC/replay, consistency, storage/cost, repair/tenant filtering.

### Exercise 27 — Java Gating Code

`MUST M1` has status UNKNOWN; all `COULD` items score 5/5.

**Question:** What must `eligible` be?

**Hint:** `false` until M1 PASSES.

### Exercise 28 — Review Triggers

A team chose a self-managed cluster because they had 5 SREs; a year later only 1 remains.

**Question:** Should they re-evaluate?

**Hint:** Yes; the ops capacity assumption changed.

### Exercise 29 — Scoring

Two Shoulds have weights 3 and 1. Candidate A scores 5 and 2.

**Question:** Weighted score?

**Hint:** \((3\times5+1\times2)/4=4.25\); only applied after Must gates.

### Exercise 30 — Complete Decision Design

A Java SaaS must pick data stores for three use cases:

```text
A. Orders and inventory
   - 5,000 peak writes/s
   - conditional reservation
   - tenant isolation
   - recoverable data

B. Session cache
   - 100,000 peak reads/s
   - 30-minute TTL
   - source can rebuild/re-auth

C. Product search
   - full-text + facets
   - source updates visible within 5 seconds
   - tenant-scoped queries
```

Preliminary options: MongoDB, Cassandra, Redis, DynamoDB, Elasticsearch/OpenSearch, multi-store combinations, and an RDBMS baseline.

**Tasks:**

1. Identify source of truth and data characteristics for A/B/C.
2. Write at least 6 Musts for A, 4 Musts for B, and 5 Musts for C.
3. Classify 10 convenience features unnecessary for launch day.
4. Define numeric/test acceptance criteria for each Must.
5. Propose suitable data models/query patterns per candidate.
6. Build a PASS/FAIL/UNKNOWN matrix without auto-filling PASS when data is missing.
7. Propose concurrency, tenant security, durability, N−1, and restore tests.
8. Calculate TCO including operations, replicas, egress, backups, and migration.
9. Score Should/Could only after gates, with weights and confidence.
10. Write an ADR with decision, alternatives, risk owners, and review triggers.

**Hint:** You do not have to pick one database for all three use cases. Separate transactional sources, rebuildable caches, and search read models; optimize each part's requirements and cost the full architecture.

## 69. References and Evidence Sources

When evaluating real products, check documentation for the **exact version, SDK, region, tier, and deployment**:

- MongoDB manual: https://www.mongodb.com/docs/manual/
- MongoDB Java Sync Driver: https://www.mongodb.com/docs/drivers/java/sync/current/
- Apache Cassandra documentation: https://cassandra.apache.org/doc/latest/
- Redis documentation: https://redis.io/docs/latest/
- DynamoDB Developer Guide: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html
- Elasticsearch documentation: https://www.elastic.co/docs/
- OpenSearch documentation: https://docs.opensearch.org/
- Couchbase Server: https://docs.couchbase.com/server/current/
- Neo4j operations: https://neo4j.com/docs/operations-manual/current/
- PostgreSQL documentation: https://www.postgresql.org/docs/current/
- Oracle Java documentation: https://docs.oracle.com/en/java/
- OpenTelemetry: https://opentelemetry.io/docs/
- OWASP authorization cheat sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- AWS Well-Architected Framework: https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- RFC 2119 (requirements keywords): https://www.rfc-editor.org/rfc/rfc2119
- RFC 8174 (requirements keywords clarification): https://www.rfc-editor.org/rfc/rfc8174

These links verify capabilities and support status, not replace PoCs or restore drills. The word `MUST` in RFCs has its own standardized context; in architectural decision records, every Must still needs specific business constraints and acceptance tests.

## 70. Conclusion

**Mandatory requirements determine whether an option qualifies for selection; convenience features only add value among already-qualified options.** Picking NoSQL by feature counts or marketing scores easily obscures decisive factors such as tenant isolation, idempotency, durability, correctness, core queries, RPO/RTO, and team operational capacity.

A reliable process starts from **workload and business invariants**, turning every vague statement into criteria with scope, owner, threshold, and evidence. Next come **PASS/FAIL/UNKNOWN hard gates** and high-risk PoCs, followed by comparing Should/Could using weights, total cost, and evidence confidence. Native features can accelerate delivery yet do not prove system-level outcomes; workarounds only pass once designed, tested, and priced properly.

Ultimately, the decision must state **use-case scope, assumptions, accepted risk level, rejected alternatives, revisit conditions, and migration/rollback paths**. Sometimes the right answer is picking different NoSQL stores for source data, cache, and Search; sometimes it is keeping an RDBMS that meets requirements; and sometimes it is withholding product approval until unclear Musts are verified. **Selection quality comes from evidence that non-negotiable conditions are satisfied, not from the length of a feature checklist.**
