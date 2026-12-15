# Regression testing after schema changes

## 1. Objectives and why testing is needed

After this lesson, learners will be able to:

- Explain what regression testing after schema changes is and why **technically compatible schemas** can still create privacy risks.
- Classify schema changes across databases, APIs, events, data warehouses, logs, and derived data.
- Build an impact matrix from **data field → processing purpose → consuming services → access permissions → retention/deletion → tests**.
- Write test cases proving no new personal fields leak, implicit permissions do not expand, and data subject rights workflows remain intact.
- Design migration strategies, producer–consumer compatibility tests, phased rollouts, rollbacks, and data reconciliation.
- Thoroughly test commonly overlooked paths: exports, search, caches, webhooks, analytics, backups, queues, and partner systems.
- Record evidence, release criteria, and post-deploy schema drift monitoring plans.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, privacy protection must span the entire personal data lifecycle: purpose specification, collection reduction, transparency notices, data subject rights, Privacy by Design, sharing governance, retention, deletion, and privacy impact assessments. The **Testing and Verification** chapter turns those principles into implementation evidence.

**Scenario:** a team adds `date_of_birth` to the `customer` table for an approved feature. The migration succeeds, legacy APIs still return HTTP 200, and all functional tests stay green. However, the application serializes the whole customer object, sending birthdates into responses, caches, and webhooks to clients that never needed them. That is a **privacy regression** even though the API continues operating normally.

> **Core principle:** post-schema-change testing asks not only "can data still be read/written?" but also "**who can receive which fields, for what purpose, for how long, and can it still be erased or corrected properly?**"

## 2. What is a schema and at which layers does it change?

A **schema** describes the structure, types, constraints, and/or semantics of data at a system layer. A single personal attribute can appear across multiple schemas.

| Layer | Schema examples | Common changes | Privacy risk |
| --- | --- | --- | --- |
| Database | Tables, columns, keys, constraints, indexes | Adding `birth_date` column; splitting `contact` table | Old queries or permissions expand to sensitive fields. |
| API | OpenAPI, JSON Schema, GraphQL types | Adding profile attribute; changing default fields | Old clients or SDKs accidentally receive unneeded data. |
| Messages/events | Avro, Protobuf, JSON events | Adding property, changing optional to required | Every subscriber, DLQ, or analytics tool receives extra data. |
| Analytics stores | Data warehouse tables/views, ETL mappings | Joining new sources, changing identifier keys | Cross-purpose data linkage, re-identification. |
| Logs/telemetry | Event log schemas, trace attributes | Adding raw requests or user attributes | Logs turn into a secondary personal data store. |
| Caches/search | Document mappings, search indexes | Indexing additional profile fields | Search or caches leak restricted data. |
| Backups/exports | CSV files, manifests, snapshots | Adding columns to default reports | Data spreads to out-of-scope recipients. |

**Schema changes do not always create a new API version.** A database schema can change while the API interface stays untouched; conversely, an SDK can add telemetry changing the data flow without touching the database. Therefore testing must follow the **data flow**, not just diff one contract file.

### 2.1. Distinguishing three defect types

- **Functional regression:** clients fail to parse because a field was renamed or changed type.
- **Security regression:** unauthorized access, BOLA/IDOR, scope expansion, cross-tenant mixups.
- **Privacy regression:** collecting, disclosing, reusing, retaining, or failing to delete data outside defined purposes/conditions; can occur even without anyone breaking authentication.

A single change can trigger all three. For example, adding `sensitive_note` to a DTO may stay API-compatible while violating data minimization and exposing sensitive information to users authorized only for general profiles.

## 3. From schema diff to data impact assessment

When opening a pull request or proposing a migration, identify **which fields actually change** and **which systems read/write/transmit them**.

### 3.1. Catalog of changes to test

| Change type | Example | Testing question |
| --- | --- | --- |
| **Additive** | Adding optional `health_indicator` field | Is the field auto-returned, logged, or pushed to legacy consumers? |
| **Breaking** | Renaming `phone` to `phone_number` | Do old clients, deletion jobs, or exports still function? |
| **Semantic** | `status` shifts meaning from `active_account` to `marketing_opt_in` | Does reuse misapply purpose despite unchanged type? |
| **Type/precision** | `date` → `timestamp` with timezone | Does it alter behavioral inference, ordering, retention, or calculations? |
| **Nullability/default** | `consent_state` default changes `false` → `true` | Does it expand processing without a valid condition? |
| **Constraints/indexes** | Dropping unique `(tenant_id, record_id)` | Could it cause wrong-person or cross-tenant access? |
| **Identifiers** | Introducing shared `user_id` across services | Does it increase cross-profile linkability beyond purpose? |
| **Data migration** | Copying old records into an analytics table | Is historical data eligible for the new purpose before backfill? |
| **Deletion/retention** | Splitting a table without updating deletion jobs | Does it leave orphaned copies or extend retention? |
| **Consumer contracts** | Event adds `customer_email` | Do old subscribers receive and store the field even without reading it? |

### 3.2. Minimal change record

Every schema change with potential personal-data risk should record:

1. **Change ID / owner / version:** who proposed and implements it.
2. **Purpose:** why the new field or structure is needed and which feature uses it.
3. **Data:** personal data category, sensitivity, origin, default value.
4. **Flows:** producers, consumers, APIs, databases, caches, logs, warehouses, partners.
5. **Authorization:** actors, resources, tenants, field-level policies, purpose.
6. **Lifecycle:** retention, correction/deletion workflows, and historical records.
7. **Compatibility:** active clients/consumers, how old and new schemas behave.
8. **Risks:** potential impacts on individuals and controls to prove.
9. **Testing:** scope, pass conditions, and evidence sources.
10. **Rollout:** canary plan, monitoring signals, stop criteria, and recovery plan.

**A successful migration does not replace purpose verification.** Copying existing data to a new store for convenient analytics can constitute a new processing activity requiring eligibility evaluation before backfilling.

## 4. Field-level and purpose impact matrix

Rather than listing endpoints alone, build a matrix at the **field or data-category** level.

| Field | Defined purpose | Storage/receiving points | Authorized access | Required negative tests |
| --- | --- | --- | --- | --- |
| `customer_ref` | Link support requests | Support API, DB, audit metadata | Authorized support service | Cannot read cross-tenant; ID kept out of public URLs when unneeded. |
| `phone_masked` | Display masked contact | Support UI | Staff with valid ticket | Response omits full phone. |
| `phone_full` | Place calls when assigned | Contact service | Authorized roles and workflows | Analytics clients never receive field; out-of-task access denied. |
| `date_of_birth` | Approved verification feature | Identity service | Specific verification team | Support/exports/v1 webhooks receive no birthdate. |
| `support_reason` | Categorize tickets | Support DB | Assigned handlers | Raw request text never flows to analytics/logs. |
| `analytics_event` | Count completed steps | Minimal event store | Aggregate analytics team | Event omits email, medical IDs, raw URLs/PII. |

**Never use a single "allowed: true" flag for every purpose.** Information permitted in one service is not automatically permitted across all services. Also evaluate **inferred or combined data**—for instance, a category code may reveal a health condition in context.

### 4.1. Questions about historical data

When adding fields or shifting semantics:

- Will older records hold `null`, a default value, or be backfilled?
- Could a default value be mistaken for genuine user choice/consent?
- Are older fields copied to partners/analytics?
- Can data collected before vs. after a purpose change be distinguished?
- When users request correction/deletion, are all legacy copies and mappings known?

For example, adding a `marketing_consent` column with default `true` converts **unrecorded choice** into **granted**. Tests must prove historical states are interpreted per policy and applicable processing conditions, never convenience defaults.

## 5. Schema compatibility levels and their limits

**Backward compatibility** typically means new consumers can read old producers' data or old clients still work with new servers, depending on context; **forward compatibility** typically concerns old consumers reading new producers' data. Define these terms clearly for each contract type, since tools and schema registries enforce distinct conventions.

| Situation | Technical issue | Privacy issue |
| --- | --- | --- |
| Producer v2 adds optional field | Do old consumers ignore unknown fields? | Consumers may still **receive and persist** out-of-purpose fields. |
| Producer v2 drops field | Do old consumers crash or apply wrong defaults? | Do they skip permission/consent checks when the field is missing? |
| Consumer v2 requires new field | Do historical events lack the field? | Is historical data backfilled outside original purpose? |
| New event version adds identifier | Does schema parser accept it? | Does it join previously isolated datasets? |
| API v2 expands enum | Do old clients recognize the new enum? | Could a new enum value grant broader permissions? |

**Key lesson:** a system can achieve flawless schema compatibility yet still violate minimization or purpose limitation. Every schema diff touching personal data must pass **a privacy review independent of compatibility checks**.

### 5.1. Sensible consumer policies

- Producers emit only **minimal fields needed per event/purpose**.
- Never emit an entire entity in one event hoping consumers drop unneeded fields.
- Each consumer subscribes only to required topics and read permissions.
- Consumers validate types, schema versions, policies, and trusted data sources.
- For historical events, plan safe reading or controlled rejection; avoid replaying historical data for unassessed new purposes.
- Track un-upgraded consumers and deprecation deadlines for older versions.

## 6. Migration strategy: expand – migrate – contract

Breaking contract changes should roll out in phases to minimize downtime and verify privacy at each step.

~~~mermaid
flowchart LR
    A["Expand: safely add new structure"] --> B["Migrate: transition data/consumers controllably"]
    B --> C["Verify: reconcile data, permissions, retention, copies"]
    C --> D{"Meets release criteria?"}
    D -->|"Yes"| E["Contract: retire old fields/paths"]
    D -->|"No"| F["Halt rollout, fix root cause, reconcile data"]
    F --> B
    E --> G["Monitor & clean up legacy data"]
~~~

### 6.1. Expand

- Add new fields/tables without opening read access or auto-exposing fields in responses.
- Keep old schemas active during the required transition window.
- Define validation, tenant constraints, field-level policies, and default rules.
- Assess whether dual-writing creates extra sensitive copies or extends retention.

### 6.2. Migrate

- Upgrade services in dependency-safe order.
- Backfill only necessary data matching valid purposes and processing conditions.
- Run batched migrations with checkpoints, idempotency, and scope verification.
- Protect logs, staging tables, and CSV dumps; never store raw PII in debug folders or shared tools.
- Reconcile counts, types, nulls, tenants, identity mappings, and deletion states.
- Enable new consumers only after data flows and permissions are verified.

### 6.3. Contract

- Confirm no active clients, jobs, or consumers still require old fields or paths.
- Disable reads/writes to old columns; resolve leftover data and copies.
- Drop or archive old schemas per plan without leaving redundant stores lingering.
- Update data catalogs, retention rules, permissions, and subject-rights workflows.
- Verify rollbacks cannot accidentally restore bad configs or validly erased data.

**Do not reduce expand–migrate–contract to "add column then drop column"**: the goal is synchronizing clients, policies, data, and lifecycles along a verifiable path.

## 7. Database migration example and privacy regressions

Suppose `customer_profile` previously held `customer_id`, `tenant_id`, and `phone_masked`. Product needs `contact_preference` for an approved feature.

### 7.1. Illustrative change

~~~sql
-- Conceptual example; syntax/locking/transactions depend on DBMS.
ALTER TABLE customer_profile
  ADD COLUMN contact_preference VARCHAR(32) NULL;

-- Do not auto-backfill with "marketing_opt_in".
-- Distinguish unknown state from confirmed choice.
~~~

A new column can remain `NULL` to reflect **unrecorded**. However, `NULL` must not permit a default optional action either. Processing flows must enforce proper purpose/consent rules.

### 7.2. Regressions to test

| Risk | How to reproduce in test |
| --- | --- |
| Wrong default | Pre-migration records are not interpreted as consenting to a new purpose. |
| Excess fields in response | API v1 or unrelated clients do not receive `contact_preference` when unneeded. |
| Cross-tenant access | Tenant A accounts cannot modify Tenant B preferences. |
| Log data leaks | SQL/app/audit logs contain no raw profiles, tokens, or unnecessary sensitive values. |
| Improper backfill | Migration never copies choices from unrelated-purpose data lacking proof. |
| Incomplete deletion | On valid profile erasure, copies in new tables/read models/queues follow policy. |
| Stale data resurrection | Restores/replays never recreate erased records or revoked permissions improperly. |

### 7.3. Data reconciliation beyond row counts

Conceptual verification queries:

~~~sql
-- Numbers are examples; queries target synthetic test data only.
SELECT COUNT(*) AS missing_tenant
FROM customer_profile
WHERE tenant_id IS NULL;

SELECT tenant_id, COUNT(*) AS rows_per_tenant
FROM customer_profile
GROUP BY tenant_id;
~~~

Row counts alone are insufficient when accuracy requires verifying subject, tenant, and state. Also inspect **mappings of individual test identifiers**, consistency between old/new tables, absence of sensitive fields in APIs, and deletion workflows working on the new schema.

If production data is used for verification, enforce strict access controls and avoid dumping real identifiers into test reports. Prefer synthetic fixtures designed to trigger risk scenarios.

## 8. API contract tests: catching unintended field exposure

A frequent bug is serializing ORM entities directly to JSON. Once a database column is added, the API automatically exposes it.

### 8.1. Use DTOs/projections and allowlists

**Avoid:**

~~~typescript
// Risk illustration: entities may silently include new fields.
async function getCustomerResponse(id: string) {
  const customer = await repository.getCustomer(id);
  return customer; // May leak all fields whenever the model changes.
}
~~~

**Preferred design:**

~~~typescript
type SupportSummary = {
  customer_ref: string;
  phone_masked: string;
  ticket_status: "open" | "closed";
};

function toSupportSummary(record: {
  customer_ref: string;
  phone_masked: string;
  ticket_status: "open" | "closed";
  date_of_birth?: string;
  internal_notes?: string;
}): SupportSummary {
  return {
    customer_ref: record.customer_ref,
    phone_masked: record.phone_masked,
    ticket_status: record.ticket_status
  };
}
~~~

Projecting into a fresh object reduces leakage risk. Avoid spreading entire records or blocklisting "the two sensitive fields we remember," because newly added fields will leak next time.

### 8.2. Negative tests for prohibited data

~~~typescript
// Jest-style pseudocode; adapt to actual test runner.
test("support summary never exposes restricted fields", async () => {
  const response = await callAsSupportAgent("tenant_A", "customer_A");
  expect(response.status).toBe(200);

  expect(Object.keys(response.body).sort()).toEqual(
    ["customer_ref", "phone_masked", "ticket_status"].sort()
  );
  expect(response.body).not.toHaveProperty("date_of_birth");
  expect(response.body).not.toHaveProperty("internal_notes");
});

test("support agent cannot read a customer from another tenant", async () => {
  const response = await callAsSupportAgent("tenant_A", "customer_B");
  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toHaveProperty("date_of_birth");
});
~~~

**Why assert the exact key set?** Checking solely "no `date_of_birth`" fails when a developer later adds `diagnosis_code` or `biometric_ref`. On field-restricted endpoints, allowlist assertions catch unforeseen extra fields.

An API may intentionally let clients ignore unknown fields for compatibility, yet **the producer remains responsible for deciding which fields are disclosed**.

### 8.3. Check surfaces beyond JSON bodies

- HTTP headers, error details, GraphQL introspection, and field resolvers.
- CSV/PDF export responses, search/list endpoints, pagination, and bulk reads.
- Cache keys scoped by actor/tenant/version/policy to prevent cross-context leaks.
- API gateway logging, tracing, error tracking, and session replay.
- Client SDKs, mobile caches, and offline databases.
- OpenAPI docs and code generators accidentally exposing public getters for restricted fields.

## 9. Schema registries and producer–consumer testing

In microservice architectures, new events enter a broker and are read by many consumers. Sensitive fields **have already entered consumer storage** even before consumer code reads them.

### 9.1. Example of an over-sharing event

~~~json
{
  "event_type": "support_ticket_closed",
  "schema_version": 2,
  "ticket_ref": "tkt_123",
  "tenant_ref": "tenant_05",
  "customer_email": "test.person@example.invalid",
  "resolution_time_seconds": 7200,
  "internal_message": "Potentially sensitive exchange content"
}
~~~

If `analytics-service` only measures resolution duration, narrow the event **at the producer**:

~~~json
{
  "event_type": "support_ticket_closed",
  "schema_version": 3,
  "ticket_category": "technical",
  "resolution_time_bucket": "1_3_hours",
  "channel": "web"
}
~~~

Even minimal structures require checking broker metadata, access rights, and linkage risks in aggregate data. Never assume an email-free event is automatically anonymous.

### 9.2. Compatibility test matrix

| Producer | Consumer | Expectation | Additional privacy checks |
| --- | --- | --- | --- |
| v1 | v1 | Works under old contract. | No data outside v1 catalog. |
| v1 | v2 | New consumer reads history or handles missing fields safely. | Never infer "consented" from missing fields. |
| v2 | v1 | If compatible, old consumer handles new field without crashing. | Does not receive/store sensitive fields outside v1's purpose. |
| v2 | v2 | Full new functionality. | Permissions, purpose, retention, and minimization hold. |
| v2 historical replay | New consumer | Replayed under clear rules. | Old data is not reused for unassessed new purposes. |

Compatibility rules differ across Avro, Protobuf, JSON Schema, and specific registries; apply the organization's chosen tools and rules. **Schema compatibility checks cannot judge whether a processing purpose is valid.**

## 10. Testing pre- and post-migration data

A regression suite needs fixtures representing data **created before the change**, **in transition**, and **created after the change**.

### 10.1. Minimal fixture set

| Group | Test data | What to verify |
| --- | --- | --- |
| Old records | Lacking new fields; unknown consent/preference | No permission-expanding defaults; no crashes. |
| New records | Valid fields and rejected fields | Validation and policies enforce rules properly. |
| Empty/null fields | Missing values | App distinguishes "unknown" from "granted" or "processed." |
| Fake sensitive fields | Synthetic email, phone, fake health notes | Not leaked in responses/logs/events. |
| Multi-tenant group | Tenant A/B resources, overlapping local IDs if allowed | Zero cross-tenant reads/writes/deletes. |
| Deleted/pending-deletion data | Tombstones or workflow states | Migration/restore/replay never resurrect data improperly. |
| Changed representative rights | Caregiver with revoked authority | New clients/schemas never reopen access. |
| Boundary records | Long strings, new enums, timestamps/timezones, Unicode | No raw log dumps or corrupt truncation. |

Never use real health or biometric profiles merely for "realistic test coverage" without genuine necessity and strong safeguards. Generate synthetic data patterned to expose schema bugs.

### 10.2. Distinguish data migration from purpose expansion

Migrating data to preserve existing feature integrity differs from **backfilling previously collected data for a new analytics purpose**. Before moving historical records to new consumers/destinations, establish:

1. Original purpose vs. new purpose.
2. Applicable processing conditions, notices, choices, or rights under law.
3. Necessity and feasibility of reducing historical data volume.
4. Retention and rights fulfillment capability in the target store.
5. How to prove selected records stay strictly within scope and permissions.

**Never treat backfilling as an automatic technical step** whenever a schema changes.

## 11. Regression tests for access control and purpose limitation

Schema changes can alter query filters or policy mappings. For example, splitting `contact` into `contact_details` while a legacy API runs a `JOIN` missing a tenant predicate.

### 11.1. Authorization matrix to cover

| Actor | Resource | Action | Purpose | Expectation |
| --- | --- | --- | --- | --- |
| Support agent A | Assigned ticket in tenant A | read summary | CUSTOMER_SUPPORT | Allowed for minimal fields only. |
| Support agent A | Unassigned ticket in tenant A | read contact | CUSTOMER_SUPPORT | Denied if policy requires assignment. |
| Support agent A | Profile in tenant B | read/export | CUSTOMER_SUPPORT | Denied; returns no sensitive details. |
| Analytics service | Full personal profile | read | PRODUCT_ANALYTICS | Denied if aggregate data suffices. |
| End user | Own profile | update preference | ACCOUNT_SETTINGS | Verify identity and resource scope. |
| Caregiver | Child profile outside valid authority | read | CARE_MANAGEMENT | Denied with appropriate audit metadata. |

**OAuth scopes, roles, or purpose headers are insufficient if client-asserted.** The server must verify actor, workflow, tenant, resource, and applied processing conditions. Tests must run through the real authorization enforcement point, not mock `authorize` to `true`.

### 11.2. Special focus when changing keys and relationships

When changing primary keys, foreign keys, `tenant_id`, or representative relationships, test:

- JOINs never drop tenant conditions.
- By-ID lookups cannot fetch records sharing the same ID in another tenant.
- Policies tied to resource owners and relationship status are not bypassed.
- Caches, search indexes, export jobs, and audits do not rely on stale mappings.
- Delete cascades and retention neither erase wrong people's profiles nor leave orphaned copies.

## 12. Regressions in retention, deletion, and data subject rights

After splitting tables or adding events, rights workflows may lose track of where data resides.

### 12.1. Every schema change must update data lineage

~~~mermaid
flowchart TD
    A["Source data record"] --> B["New table / Read model"]
    A --> C["API / Cache"]
    A --> D["Event bus / DLQ"]
    D --> E["Analytics / Warehouse"]
    E --> F["Approved partners"]
    A --> G["Backups"]
    H["Access / correction / deletion request"] --> A
    H --> B
    H --> C
    H --> D
    H --> E
    H --> F
    H --> G
~~~

This diagram is an inventory framework; exact obligations per copy depend on data type, purpose, processor role, and valid retention conditions.

### 12.2. Rights test cases to re-run

- **Access:** are newly added data scopes discovered when subjects request info?
- **Correction:** when source fields change, do read models, search indexes, and derived reports reflect updates?
- **Deletion:** are records in new tables, events, caches, and vendors processed per workflow?
- **Restriction/choice withdrawal where applicable:** does a new consumer keep processing old data from queues?
- **Exportability:** where data provision is required, do export schemas omit needed fields or leak others' data?
- **Processing evidence:** do audit logs capture request ID, target systems, and status without copying entire sensitive profiles?

### 12.3. Example cross-schema deletion test

~~~text
Given:
  subject_A has records in customer_profile, support_cache, and analytics_index
  subject_B has independent records in the same tenant
  A deletion request for subject_A is verified and accepted
When:
  deletion workflow runs against the new schema
Then:
  every in-scope data store reports verified completion status
  zero copies of subject_A resurrect via replay or faulty restore
  subject_B remains completely untouched
  any mandatorily retained records (if any) have restricted access/purpose/retention
  audits store no raw sensitive details of subject_A
~~~

Where backups or partner systems cannot erase instantaneously due to architecture or obligations, define timelines, restriction controls, and follow-up checks—never claiming "erased everywhere" without evidence.

## 13. Testing logs, analytics, and auxiliary systems

New schemas can expose data in places unit tests overlook.

### 13.1. Common leak paths

- Loggers serializing full requests, responses, or entities post-migration.
- Error tracking capturing SQL queries with parameters, free-text messages, or tokens.
- APM/tracing auto-collecting HTTP headers, URL queries, baggage, or custom attributes.
- Analytics SDKs reading new fields from data layers or recording page titles/referrers.
- Session replay/DOM autocapture recording newly added form inputs.
- Search indexes storing sensitive fields queried by broad APIs.
- CSV exports running `SELECT *` or listing all ORM attributes.
- Webhooks emitting new entities to old recipients despite "compatible" schemas.
- Dead-letter queues keeping error payloads with PII longer than primary storage.
- Backups or staging environments holding unhandled production data.

### 13.2. Testing with fake identifying markers

Use **safe synthetic data**, such as `test.person@example.invalid`, fake tokens, and placeholder health strings, to test:

1. Submit data via test APIs or UI.
2. Inspect requests/responses, event buses, logs, traces, analytics, and export stores.
3. Confirm fields appear strictly in approved places and scopes.
4. On detecting leaks, log **field name, origin, destination, test ID**; never paste real data into tickets.
5. Add negative regression tests so the flaw cannot return.

Regex PII scanners are only a secondary aid; internally named fields, custom encodings, or indirect linkability can evade scanners. **Schema allowlists and data-flow reviews remain foundational.**

## 14. Structuring test suites around the change matrix

Manual re-testing of everything is unnecessary, provided impact scope is mapped accurately.

| Area | Test suite | Pass criteria |
| --- | --- | --- |
| Database schema | Forward migrations, constraints, old/new data | Zero unintended data loss; tenant and foreign keys valid. |
| API contracts | OpenAPI diffs, response keys, backward compatibility | No out-of-allowlist fields; old clients operate per published scope. |
| Authorization | Roles/tenants/objects/purposes | Insufficient privileges denied on server. |
| Event contracts | Producer–consumer matrix, registry checks | No out-of-scope consumer receives/persists new fields. |
| Analytics | SDK/collector payloads, schema allowlists | No sensitive fields or unnecessary identifiers sent. |
| Rights workflows | Access, edit, delete, restrict, export where applicable | New data and copies processed properly; others unaffected. |
| Retention | TTLs, purge jobs, queues, backups, vendors | New fields/tables carry retention limits and execution proof. |
| Auditing | Actor, resource, purpose, decision, outcome | Sufficient investigation metadata; zero raw profiles/secrets. |
| Resilience | Retries, replays, partial migration, rollbacks | No erased-data resurrection or reopened bad permissions. |
| Release | Canaries and production monitoring | No leak/auth-flaw signals; metrics within approved bounds. |

### 14.1. High-priority risks

Prioritize pre-release tests whenever changing:

- Health, biometric, financial, or children's data fields.
- Columns or relationships governing access: `tenant_id`, `resource_owner`, `caregiver`, `policy_ref`.
- Consent, preference, purpose, legal hold, or deletion marker states.
- Cross-source identifiers or fields linking users across datasets.
- Exports, webhooks, event buses, backfills, or third-party data sharing.
- Retention, batch purges, backup/restore, or subject-rights workflows.

## 15. Integrating testing into CI/CD workflows

Pipelines should block releases when critical tests fail or mandatory reviews remain incomplete.

~~~mermaid
flowchart TD
    A["Pull request: schema diff"] --> B["Data classification & data-flow impact"]
    B --> C{"New personal fields/flows or changed purpose?"}
    C -->|"Yes"| D["Privacy review + update data inventory"]
    C -->|"No"| E["Contract/migration/rights tests"]
    D --> E
    E --> F{"Critical test suite passes?"}
    F -->|"No"| G["Block merge/deploy & fix"]
    F -->|"Yes"| H["Controlled deployment / canary"]
    H --> I["Compare payloads, permissions, logs, & metrics"]
    I --> J{"Zero regression signals?"}
    J -->|"No"| K["Halt rollout, isolate flows, remediate propagated data"]
    J -->|"Yes"| L["Expand rollout, archive evidence, monitor"]
~~~

### 15.1. High-value automations

1. Diff DDL, OpenAPI, and governed event schemas.
2. Classify new fields against the data catalog; require owners to confirm unclassified fields.
3. Run linters/schema compatibility checks and migrations on synthetic data.
4. Run response/event negative tests: **zero excess fields**.
5. Run BOLA/IDOR, tenant, scope, and purpose tests for affected resources.
6. Run rights/retention tests with fixtures spanning old and new schemas.
7. Scan payload deltas in logs, analytics, webhooks, and dead-letter queues in test environments.
8. Generate evidence reports linked to commit, schema version, tests, and owner sign-off.

### 15.2. Things CI must not auto-approve

A schema checker cannot decide whether reusing birthdates for marketing aligns with the original purpose. All tests passing does not prove a purpose was disclosed, a partner is permitted to receive data, or a privacy impact assessment is unnecessary.

**CI/CD enforces already-decided controls**; it never replaces human decisions on purpose, processing conditions, and risks to individuals.

## 16. Canary rollouts, observability, and rollbacks

Production schema changes can surface regressions visible only with live data, high traffic, or unknown consumers. Plan version-aware monitoring.

### 16.1. What to measure?

| Signal | What it catches |
| --- | --- |
| New JSON/event fields hitting old clients/consumers | Field leaks or broken contracts. |
| DENY/ALLOW access ratios by tenant | Broken permissions or unapplied policies. |
| Anomalous export/download volumes | Unexpected bulk data extraction. |
| Schema validation failures | Producer/consumer version skew or bad mappings. |
| Sensitive data in logs/telemetry | Logger, SDK, or error-tracking regressions. |
| Deletion/retention workflow errors | New copies omitted from lifecycle handling. |
| Queue lag and DLQ volume | Stuck migrations/replays risking stale overwrites. |
| Data/null distributions | Flawed backfills, lost values, or unsafe defaults. |
| Consumer/version adoption | Legacy clients lingering or un-upgraded destinations. |

Monitoring should rely on **counts, reference IDs, and essential metadata**, never copying personal data into dashboards for "quick checks."

### 16.2. Rollbacks do not rewind data history

Rolling back code does not automatically:

- Recall responses already sent to clients.
- Delete fields ingested into vendor stores.
- Scrub raw data from logs, queues, backups, or exports.
- Undo backfilled data or destructive schema migrations.
- Restore subject-rights boundaries if extra copies were created.

Distinguish clearly:

- **Code/config rollback:** restore safe app version or policy.
- **Schema rollback/forward-fix:** restore compatibility without corrupting data.
- **Data remediation:** clean up generated copies, fields, and permissions.
- **Incident response:** if improper disclosure or processing occurred, assess impact and notification duties.

For potentially destructive migrations, prepare **roll-forward** fixes and controlled backup/restore plans rather than assuming DDL reversal is safe. Verify validly erased records, permission changes, and retention before restoring.

## 17. Practice scenario: adding a health data field

An appointment booking platform adds `chronic_condition_flag` to profiles to support an approved clinical workflow. The system includes an appointment API, notification service, analytics, CSV reports, and backups.

### 17.1. Potential risks

- Appointment API returns whole entities, leaking the new flag to users viewing only schedules.
- Notification service receives events with `chronic_condition_flag` despite needing only reminder times.
- Analytics links the new field to user IDs, building behavioral profiles.
- CSV reports export the field to admin clerks lacking clinical duties.
- Error logs capture raw requests when validation fails.
- Valid deletion requests clean only legacy tables, missing newly derived tables.
- Retention fails to distinguish clinical-care data from aggregate statistics.

### 17.2. Proposed test matrix

| Case | Input | Expectation |
| --- | --- | --- |
| T01 | Old record lacking condition flag | No misleading default assigned; UI and API follow policy. |
| T02 | User views own schedule | Only appointment fields returned; zero `chronic_condition_flag` in response. |
| T03 | Assigned clinician accesses right workflow | Field appears only when role, resource, and purpose allow. |
| T04 | Other staff or other tenant | Receives no field; errors never reveal value. |
| T05 | Reminder event emitted | Zero `chronic_condition_flag` in events, queues, DLQs, or notifications. |
| T06 | Admin CSV export | Headers and rows exclude the new health field. |
| T07 | Trigger validation error with test value | Errors/logs contain zero plaintext sensitive field values. |
| T08 | Valid deletion request | Handled per policy in source tables, read models, exports, and copies. |
| T09 | Replay v1 and v2 events | Never push new field to legacy consumers or unpermitted purposes. |
| T10 | Rollback/canary | Resurrects neither stale permissions nor deleted records. |

### 17.3. Rollout expansion criteria

Proceed with wider rollout only when:

1. All critical sensitive-field and authorization tests pass.
2. Data flows and purpose for the new field are confirmed.
3. Consumers and exports are verified against schema allowlists.
4. Retention, deletion, copies, and vendor duties are reviewed.
5. Canaries show zero field leaks in responses, logs, analytics, or webhooks.
6. Accountable teams hold evidence and have resolved uncertainties.

**Important:** deploying a schema for a clinical workflow does not authorize reusing that data for research, advertising, or AI training. New purposes require independent assessment.

## 18. Example auditable regression test report

A solid report goes beyond "tests passed." It states scope and versioned evidence.

~~~yaml
change_id: SCH-2026-011
schema_changes:
  - customer_profile.contact_preference
  - support_ticket_closed.v3
change_type:
  - database_additive
  - event_contract_change
data_categories:
  - account_preferences
  - support_activity_metadata
affected_components:
  - customer-api
  - support-service
  - notification-consumer
  - analytics-consumer
privacy_review:
  purpose_confirmed: true
  data_flow_reviewed: true
  historical_backfill_approved: false
tests:
  - name: api_response_allowlist
    status: passed
  - name: tenant_authorization
    status: passed
  - name: event_consumer_matrix
    status: passed
  - name: deletion_propagation
    status: pending
release_decision: blocked
reason: "Deletion propagation has not been verified"
evidence_refs:
  - build-report-reference
  - schema-diff-reference
owner: data-platform-team
~~~

This is illustrative data; a real system records exact versions/commits, environment, approvers, and evidence storage locations. **Never record `release_decision: approved` while critical tests are pending** without an authorized process decision and explicit permitted conditions.

### 18.1. Evidence checklist

- Accurate schema diff and approved change purpose.
- Test run outputs across both legacy and new data.
- Proof excess fields do not appear in APIs/events/exports.
- Proof tenant, resource, and purpose permissions enforce limits.
- Verification of in-scope logs, analytics, caches, queues, and vendors.
- Execution results for deletion, retention, and historical data.
- Documented owners for exceptions or open unknowns.
- Consistent versions across code, config, schemas, tests, and rollout state.

## 19. Common mistakes in schema regression testing

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only that migrations succeed | Misses fields leaking via APIs, events, exports, or logs. | Combine data-flow and E2E negative tests. |
| Assuming optional fields are always safe | Legacy consumers still receive unneeded data. | Enforce field/purpose authorization at producers. |
| Validating JSON Schema only for required fields | Misses extra unapproved fields. | Assert exact allowlists and runtime behavior. |
| Backfilling legacy data by default | Can shift purposes or misinterpret consent. | Review historical data conditions and mappings. |
| Ignoring old schemas during migration | Old clients/events error or apply wrong defaults. | Maintain v1/v2 fixtures and compatibility matrix. |
| Testing UI only | Direct APIs, search, batches, and exports still leak data. | Test servers, brokers, storage, and secondary paths. |
| Logging raw payloads to debug | Duplicates sensitive data into logs. | Synthetic test data, minimal metadata, masking/allowlists. |
| Skipping cross-tenant tests after key changes | Leaks records across organizational customers. | Re-test authorization whenever JOINs, caches, or mappings change. |
| Omitting new tables from deletion workflows | Erasure requests become incomplete. | Maintain data lineage and deletion propagation tests. |
| Not knowing which consumers read events | Pushes extra data to unapproved recipients. | Maintain producer/consumer inventories, registries, and ACLs. |
| Running tests with unnecessary real data | Creates new risks inside test environments. | Synthetic fixtures and controlled test environments. |
| Rolling back only code | Shared or backfilled data remains at destinations. | Data remediation and copy-cleanup plans. |
| Treating green CI tests as approval for new purposes | Misses legal bases, transparency, or impact assessments. | Pair engineering with privacy review; never auto-approve via CI. |

## 20. Pre-release checklist

- [ ] Identified all changing schema layers: database, API, event, log, index, warehouse, export, or multi-layer.
- [ ] Produced data-flow diff: sources, processors, consumers, partners, caches, queues, backups.
- [ ] New/redefined fields classified with clear owners and purposes.
- [ ] Evaluated processing conditions, minimization, transparency, and rights if purpose/scope changed.
- [ ] Schema compatibility verified across producers–consumers and old/new clients.
- [ ] All APIs/DTOs/events emit only permitted fields; negative tests hunt excess fields.
- [ ] Authorization enforcement points verify actor, action, resource, tenant, purpose, and policy.
- [ ] Database migrations/backfills use checkpoints, idempotency, and old/new reconciliation.
- [ ] Zero fake consent/preferences created from defaults or ambiguous historical states.
- [ ] Exports, search, caches, webhooks, logs, traces, SDKs, analytics, and DLQs tested for sensitive data.
- [ ] Retention and subject-rights workflows updated for new tables, events, and copies.
- [ ] Deletion/correction/access requests tested end-to-end across data flows per applicable law.
- [ ] Fixtures use synthetic data, covering pre-change records and sensitive groups where needed.
- [ ] Canaries monitor schema drift, field leaks, broken permissions, and export anomalies.
- [ ] Rollout blockers, rollback/roll-forward, data remediation, and owner approvals defined.
- [ ] Test reports specify code/schema versions, evidence, and unverified areas.

## 21. Self-check questions

**Question 1.** A v1 API keeps working after adding a `health_note` column. Why is verifying `200 OK` and valid JSON parsing insufficient?

*Hint:* response serialization, field-level authorization, caches, exports, and legacy client purposes.

**Question 2.** A v2 event adds an optional `customer_email` field. v1 consumers ignore unknown fields without errors. Why is there still a privacy risk?

*Hint:* brokers, DLQs, consumer storage, and out-of-purpose data destinations.

**Question 3.** A `marketing_preference` field was added with default `true` and backfilled for old accounts. What test cases and review steps are mandatory before rollout?

*Hint:* meaning of unknown state, processing conditions, choice history, and out-of-purpose reuse.

**Question 4.** Profile deletion still deletes from `customer_profile`, while the migration added `customer_contact_cache`. How do you design tests to catch this regression?

*Hint:* data lineage, permissions on the new table, deletion jobs, caches, restores, and unaffected users.

**Question 5.** When rolling back an app release that leaked a sensitive field, what else must be checked beyond source code?

*Hint:* already-transmitted data, partners, logs, queues, caches, exports, notices, and incident response duties.

## 22. Hands-on exercise: schema regression in a multi-tenant system

A multi-organization appointment platform currently has:

- Table `appointment(id, tenant_id, subject_ref, start_time, status)`.
- API `GET /appointments/{id}` and search lists.
- Event `appointment_created` sent to `notification-service`.
- `analytics-service` receiving completion counts.
- Per-organization data deletion and retention mechanisms.

Proposed changes:

- Add `health_reason` and `caregiver_ref` columns.
- Update API DTO by serializing the entire entity.
- Add `health_reason` to the event so "whichever consumer needs it can use it."
- Backfill `caregiver_ref` from historical records.
- Update search index without updating the deletion workflow.

**Tasks:**

1. Build a schema diff table and classify new data; describe at least six privacy risks.
2. Identify who genuinely needs `health_reason` and `caregiver_ref` and for what purpose.
3. Diagram data flows from API/DB to caches, events, notifications, analytics, indexes, backups, and partners if any.
4. Write a **v1/v2 consumer matrix** specifying unknown-field handling, historical data, and replays.
5. Propose replacement DTO/projections and event schemas that avoid propagating health information.
6. Write at least eight test cases covering field allowlists, cross-tenant access, caregiver representation, backfills, logs, exports, deletion, and restore.
7. Design an expand–migrate–contract plan plus canary/rollback criteria.
8. Identify issues requiring privacy/legal review independent of technical tests.
9. State what evidence permits launch and what conditions must block release.

**Completion criteria:** clearly answer **who, which data, which flows, and which processing conditions the schema change affects**, prove access and out-of-purpose sharing do not expand, and preserve retention, correction, deletion, and data subject rights.

## 23. Conclusion

**Regression testing after schema changes** verifies both **system correctness** and **personal data processing boundaries** after every structural or semantic change. Adding an optional field, altering a key, adding a consumer, or backfilling an old table can reshape identifiability, access, sharing, retention, and deletion.

An effective process pairs **schema diffs, data-flow reviews, contract tests, negative privacy tests, controlled migrations, subject-rights tests, canaries, and operational evidence**. Only when data continues to be processed for the right purpose, right recipients, right duration, and with verifiable proof is a schema change truly safe under **Privacy by Design**.
