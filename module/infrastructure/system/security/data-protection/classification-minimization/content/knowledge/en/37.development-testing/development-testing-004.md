# Seed data minimization: Just enough initialization and test data without cloning sensitive information

> **Chapter:** Development and testing  
> **Topic:** Seed data minimization  
> **Module scope:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Design data classification and minimization policies from inventory and sensitivity labeling to defining processing purpose and sharing scope. Learners apply masking, collection limitation, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning Objectives

After learning, learners can:

1. Explain **seed data minimization** in development, testing, CI, staging, demo, and local environments; distinguish reference configuration seeds, fixtures, synthetic test data, golden samples, and production clones.
2. Determine **testing purpose, assertions, data contracts, dependency graphs, and environment boundaries** before generating or loading data.
3. Create **the smallest number of records, columns, level of granularity, retention duration, and copy count sufficient to prove behavior**, instead of using production dumps for every test.
4. Design **completely fictitious seeds**, with identifiers/contact addresses that cannot accidentally be used to send real emails, SMS, payments, or API calls.
5. Create fixtures that are **deterministic, idempotent, namespaced, tenant-isolated, collision-free during parallel tests**, while still reflecting PK/FK constraints, state machines, time, and access permissions.
6. Choose the right **valid, invalid, boundary, negative security, performance, anonymization/masking, deletion/retention, and data quality** scenarios.
7. Control seed loading permissions, database profiles, migration/seeding scripts, Spring Boot, SQL, test containers, transaction rollbacks, and cleanup.
8. Identify sensitive data in **free text, files/PDF/OCR, logs, events, DLQs, database snapshots, caches, analytics/AI, and CI artifacts** even when the seed table looks like fake data.
9. Assess risks when using **production-derived masked datasets**, restrict real sources, and apply approval/lineage/privacy testing when exceptions exist.
10. Build **policy-as-code, seed manifests, automated tests, evidence, and a logistics case study** to operate seeds across their lifecycle and verify zero data leakage.

## 1. What is seed data minimization?

**Seed data** is data loaded into a system environment to establish an initial state so the application can run, be demoed, or be tested. It can be a few reference codes, a fake user, a set of roles/permissions, or thousands of simulated records for performance testing.

**Seed data minimization** requires generating and loading only the **records, attributes, relationships, time spans, precision, and copies necessary** for the approved purpose. Protect seed data according to **environment, recipients, duration, and linkage risk**; never assume "test data" is automatically low-sensitivity.

For example, a test checking an order-status lookup endpoint usually only needs:

~~~text
Tenant:        SYN-TENANT-A
Actor:         SYN-ACTOR-A
Order:         SYN-ORDER-A-001
Status:        DELIVERED
Assignment:    actor has allowed access to this order
Expected:      GET status returns DELIVERED
~~~

That test **does not need** phone numbers, real addresses, full delivery documents, recipient photos, payment history, or a production snapshot containing one million orders.

### 1.1. Minimal seed is not simply the fewest rows

An anti-cross-tenant read test may require **two tenants and two orders sharing the same local reference**, plus an unauthorized role. Creating only one tenant/one happy-path row yields few rows yet **fails to verify security**. Minimization means **the least data that still suffices for testing**, not omitting critical scenarios.

### 1.2. Why is seed data often overlooked in privacy reviews?

- Test databases are assumed to contain "no user data".
- Developers often copy a production record to reproduce a bug and commit it into fixtures.
- Sample CSV/JSON files become the default dataset across many environments.
- A file named **sample, dummy, fake, or demo** may hold real records with renamed labels.
- CI artifacts, logs, screenshots, and test reports create new copies.
- Tests may call real **email/SMS/payment/webhook/AI providers**.
- After testing finishes, data persists in volumes, snapshots, or caches longer than the purpose.

### 1.3. Claims require evidence

The claim "all seed data is synthetic" requires **provenance and source testing**, not just table names. A production row with its phone number replaced can still retain **addresses, exact timestamps, free-text notes, document metadata, or linkage keys**.

## 2. Distinguishing reference data, seed, fixture, synthetic, and production clone

| Concept | Nature | Governance approach |
| --- | --- | --- |
| **Reference/configuration data** | Lookups/codes the application needs to run | Can be deployed to production under change control |
| **Development seed** | Sample data helping developers run locally | Synthetic, sandboxed, cleaned up, and scoped |
| **Test fixture** | Data with expected outcomes for a test | Bounded, deterministic, scenario-specific |
| **Factory-generated data** | Data generated from rules/constraints/seeds | Has guardrails, easy to reproduce |
| **Synthetic data** | Fictitious data or data generated by a simulation model | Not anonymous by default if trained on real sources |
| **Golden dataset** | Reference dataset for regression/benchmarking | Versioned, reviewed for source/labels/retention |
| **Masked production sample** | Real data with certain fields transformed | Can still be linkable; must review source/copies |
| **Pseudonymized production data** | Direct identifiers swapped, still linkable | Not treated as non-sensitive data |
| **Anonymized data** | Evaluated to reduce identifiability per appropriate standards | Requires evidence and bounded claims |
| **Production clone/snapshot** | Copy of all or most real data | High-risk, only under authorized exception |
| **Load-test generator** | Generates volume/traffic from a model | Needs no raw records for pure volume |
| **Migration validation fixture** | Old/new state constraints | Needs no production records if synthetic suffices |

### 2.1. Reference data can be valid in production

Codes such as **ORDER_STATUS=CREATED/DELIVERED**, approved feature flags, or country codes can be **reference/config data**, not test PII. However, a "default admin account" with a static password in a reference seed is a serious security risk. **Schema/config seeds and user/demo seeds must be separated**.

### 2.2. Fixtures differ from shared seeds

A fixture should have a clear purpose and expected assertion:

~~~text
scenarioRef: AUTHZ-CROSS-TENANT-DENY
fixtureSet: 2 tenants + 2 orders + 2 actors
expected: actor A cannot read order B
cleanup: rollback or scoped delete
~~~

A shared seed for local demos may contain slightly more rows, but should not dump every negative scenario or bulk dataset into the same default database.

### 2.3. Golden does not mean production

A long-lived regression dataset should be **built from synthetic fixtures or evaluated, permitted sources**. Calling a production dump "golden" does not alter its purpose, classification, or retention.

## 3. Threat model: Where can seed data leak through?

| Risk | Mechanism | Mitigation |
| --- | --- | --- |
| Production record in Git | Copying real records into `.sql`/`.json` | Synthetic factories, provenance review, scanners |
| Randomly generated real contacts | Faker producing deliverable emails/phones | Safe placeholders, sandbox sinks |
| Seed accidentally run in production | Wrong boot profile/script enabled | Deployment guardrails + least privilege |
| Default credentials | Static passwords/tokens/API keys in seeds | Separate secret provisioning, test-only fake secrets |
| Cross-tenant fixture data mixing | Colliding IDs/queries missing tenant scope | Namespacing, composite keys, auth tests |
| Production snapshot loaded into staging | Convenient for testing but exposes raw fields | Exception approval or synthetic alternative |
| Sensitive free text | Notes copied from real tickets | Fictional templates, content scanning |
| Files/media | PDFs/images with real text layers or EXIF | Generated files, byte/metadata checks |
| CI artifacts containing SQL dumps | Attaching DB snapshots after test failures | Restricted artifacts and cleanup |
| Test logs/stack traces | Printing entire DTOs, SQL binds, payloads | Metadata-only logs, redaction |
| Outbound side effects | Seed phone numbers triggering real SMS | Test gateways/mocks/network deny |
| Test container volumes | Volumes left behind after job completion | Ephemeral storage, scoped cleanup |
| Long-lived uncleaned local DBs | Developers keeping snapshots for months | TTL/owner/review and automatic reset |
| Materialized/search/vector copies | Fixtures indexed/cached | Copy inventory and disposal |
| Seed widening privileges | Demo account/role with ADMIN wildcard | Minimal synthetic roles, no prod privileges |
| Too-small dataset | Missing tenancy/security bugs | Scenario coverage, not just row count |
| Too-large dataset | Increased copy/exposure/cost | Row/size budgets per suite |
| Insufficient transformation of real data | Unique timestamps/joins remain identifying | Privacy/near-duplicate/linkage review |

### 3.1. Attacker model

An adversary could be someone accessing the repository, artifact server, log viewer, shared staging DB, vendor demo account, or a test app using wrong credentials. Risk depends on **actual access paths, classification, source lineage, auxiliary join capability, and sharing scope**.

### 3.2. Source priority principle

If a use case can be tested with **zero-production-source rules**, that is usually a strong starting point. When real distributions/correlations are needed, seek **reviewed aggregate characteristics** first before considering an authorized real source with separate privacy evaluation.

## 4. From test requirements to needed data

Before generating data, write **test data requirements** mapped to assertions.

| Test type | Data requirement | Not needed by default |
| --- | --- | --- |
| Unit test | One object or a few valid/invalid values | Database/production snapshot |
| Controller/API contract | Request/response shapes, fake auth identities | Real contacts/addresses |
| Repository integration | PK/FK, NULLs, indexes, query predicates | Full production source tables |
| Security authorization | Multiple actors/tenants/roles and denied cases | Thousands of real customers |
| Workflow/state machine | Valid/invalid transitions, time ordering | Out-of-workflow records |
| Concurrency/idempotency | Same key/sequence, retries, races | Full historical production replay |
| Migration tests | Old/new schema states, edge values | Full production dump |
| Data-quality tests | Synthetic nulls, duplicates, malformed, outliers | Real dirty records |
| Performance/load | Volume, skew, relationship density, and traffic | Real identifiers |
| UI/demo | A few readable rows and safe text/images | Full event history |
| Analytics | Joins, aggregates, representative scenarios | Raw person-level rows |
| AI/RAG evaluation | Task-specific fictitious prompts/docs/chunks | Real customer chats/tickets by default |
| Deletion/retention | Active, expired, held, corrected states | Real legal cases |

### 4.1. Writing an assertion → fixture table

~~~text
Assertion: user A cannot read B's order
  requires:
    tenants: A, B
    actors: A, B
    orders: one per tenant
    collision: same local orderRef
    permissions: actor A owns only A
  does_not_require:
    phone, address, delivery_note, payment, document

Assertion: delivery status cannot go backward
  requires:
    one shipment
    versions: 4, 5
    events: newest then stale
  does_not_require:
    customer profile or external provider

Assertion: retention hold prevents destructive delete
  requires:
    one asset with synthetic holdRef
    one asset without hold
    approved disposition decision
  does_not_require:
    real evidence document
~~~

### 4.2. Do not use record count as a proxy for quality

100,000 happy-path rows can be less useful than 20 rows crafted to cover **nulls, unauthorized reads, composite FKs, retries, unique constraints, and stale deletions**. Every row should have a reason or belong to an explicit volume/load group.

## 5. Dimensions of seed minimization

| Dimension | Question | Measure |
| --- | --- | --- |
| **Collection/source** | Does it read production? | Use factories/source-free data when sufficient |
| **Row count** | How many records are needed? | Bounded fixture sizes, suite-specific |
| **Column set** | Does the test use that field? | Populate only needed fields, valid nullability |
| **Precision** | Are exact GPS/timestamps needed? | Zone/time buckets when sufficient |
| **Relationships** | How many tenants/links are needed? | Minimal valid FK graph |
| **History** | Is a whole year of events needed? | Short synthetic time window |
| **Identity** | Are real external contacts needed? | Opaque IDs/test sink references |
| **Free text/media** | Are raw documents needed? | Short fictitious templates, generated files |
| **Copies** | DBs, snapshots, logs, CI artifacts? | Ephemeral, no unnecessary exports |
| **Retention** | When does the test end? | Cleanup/TTL per workflow |
| **Recipients** | Who needs the dataset? | Restrict dev/CI/vendor scope |
| **Actions** | May the test send email/SMS? | Mocks/sandboxes, deny live egress |
| **Classification** | Is output still personally linkable? | Actual data/category review |
| **Versioning** | Are there unowned fixture versions? | Manifest, owner, expiry |
| **Performance cost** | Must massive bytes/files be created? | Seed budgets and dedicated suites |

### 5.1. Reduce source data before masking

If only testing status, do not extract **phone/address** from production and mask them; it is better **never to collect those fields**. Data minimization begins at source selection, not post-processing.

### 5.2. Separate environment scopes

A seed set for local unit tests should not be automatically copied to **staging, QA cloud, vendor demos, and performance labs**. Each environment has distinct access, regions, keys, outbound integrations, and retention.

## 6. Principles for generating seeds without production data

Prefer generating fixtures from:

1. **Authorized schemas and business constraints**.
2. **Approved enums/reference values**.
3. **Clearly namespaced synthetic identifiers**.
4. **Domain scenarios** designed by QA/engineering.
5. **Fictitious free text/templates**.
6. **Fictional clocks/timestamps** or seedable pseudo-random generators.
7. **Sandbox resources and mocks** for recipients.
8. **Reviewed aggregated distributions** if performance tests truly require them.

### 6.1. Namespacing to avoid colliding with production

~~~text
tenantRef: SYN-TENANT-A
actorRef: SYN-ACTOR-A1
orderRef: SYN-A-ORDER-0001
shipmentRef: SYN-A-SHIP-0001
evidenceRef: SYN-A-DOC-0001
eventRef: SYN-A-EVT-0001
contactRef: SYN-CONTACT-SINK-A
~~~

These IDs are **illustrative patterns**; production may use different ID formats. Ensure the namespace is blocked from real business APIs and cannot collide with real data if misconnected.

### 6.2. Test emails, phone numbers, and addresses

Never generate random realistic-looking email/phone values and send notifications. Prefer **test mail sinks, sandbox providers, non-callable fake contactRefs, documentation/testing domains, and network egress denies**. Even `example@example.test` is only demo data; sending real emails to any destination still requires guardrails.

### 6.3. Do not create "admin/admin" in default seeds

A seed containing a privileged account named `admin` and a default password can become a vulnerability if run in the wrong environment. Authorization tests should use **mock identities/synthetic users with least privilege**, temporary test credentials from a test secrets manager, unusable in production.

## 7. Seed as a minimal dependency graph

In a logistics domain, an order may require a tenant and actor, a shipment requires an order, and evidence requires a shipment. Generate data in **dependency order**, rather than copying an entire database.

~~~mermaid
flowchart TD
    A[Scenario + assertions] --> B[Choose minimal entities]
    B --> C[Synthetic tenants and actors]
    C --> D[Synthetic orders]
    D --> E[Shipments and assignments]
    E --> F[Minimal events or evidence]
    F --> G[Validate PK/FK, tenant, time, state]
    G --> H[Execute test]
    H --> I[Cleanup and verify]
~~~

### 7.1. Splitting graphs by test suite

- **Authorization suite:** 2 tenants, 2 users, 2 orders, 2 role assignments.
- **Order workflow suite:** 1 tenant, 1 order, 2 states, and 1 invalid transition.
- **Invoice relation suite:** 1 order, a few line items summing correctly.
- **Retention suite:** 1 active, 1 expired, 1 hold.
- **Performance suite:** Many formula-generated orders/events in a dedicated environment.
- **Search/OCR suite:** One synthetic document with a fake text layer and one negative document.

### 7.2. Mandatory relationship validation during generation

A generator might produce nice-looking IDs yet lack FKs, cross-tenant consistency, or business constraints. That is a data quality bug. If a test wants **deliberately invalid data**, generate it in a separate **negative-test** fixture with an explicit expected failure.

### 7.3. Do not build unused relationship chains just to feel "realistic"

A column-masking test does not necessarily need 10,000 invoices, delivery logs, and OCR documents. More dependencies expand cleanup burden and incident surface.

## 8. Deterministic seeds: Reproducible without static secrets

**Determinism** ensures re-running a test with the same inputs yields the same outputs. This is valuable for unit/integration/CI regression and bug investigation.

### 8.1. A structured test seed manifest

~~~yaml
fixtureSetRef: SYN-ORDER-STATUS-V3
generatorRef: order-fixture-factory-v2
purposeRef: order_status_integration_testing
sourceDataUsed: false
randomSeed: 20261130
fixedClock: "2026-01-01T00:00:00Z"
tenantRefs:
  - SYN-TENANT-A
  - SYN-TENANT-B
recordBudgets:
  ordersPerTenant: 3
  shipmentsPerTenant: 2
permittedEnvironments:
  - local-test
  - ci-ephemeral
expectedScenarios:
  - valid_status_lookup
  - cross_tenant_denied
  - stale_event_ignored
cleanupPolicyRef: ephemeral_test_data_cleanup
~~~

This is a **hypothetical manifest**, not a configuration that a framework executes directly.

### 8.2. Random number seeds are not secrets

A fixed seed for reproducible tests **must not be used as an encryption key, password, or security token**. When generating tokens with real authentication meaning, use secure random and separate controls; ideally **never create credentials with production privileges** in fixtures.

### 8.3. Simulated clock

Use a **fixed Clock** to test retention, expiry, or scheduling, avoiding wall-clock dependencies that cause flaky tests. However, test timezones, DST, leap days, clock skew, and expiry boundaries separately with purposeful scenarios.

### 8.4. Other sources of non-determinism

Even with a fixed `randomSeed`, tests can be non-deterministic if they depend on **global database sequences, parallel scheduling, unordered SQL results, network services, locales, timezones, or file timestamps**. Scope keys, sort results, and control time properly.

## 9. Idempotency: Running seeds multiple times without duplicating data

A seed script may be re-run due to CI retries, container restarts, local setup, or deployments. **Idempotency** prevents repeated runs from creating meaningless duplicate records, though semantics differ by seed type.

### 9.1. SQL example using PostgreSQL ON CONFLICT

~~~sql
-- Approved reference data, not user/demo data.
INSERT INTO order_status_ref (status_code, display_label)
VALUES
  ('CREATED', 'Created'),
  ('ASSIGNED', 'Assigned'),
  ('DELIVERED', 'Delivered'),
  ('CANCELLED', 'Cancelled')
ON CONFLICT (status_code)
DO UPDATE SET display_label = EXCLUDED.display_label;
~~~

This statement is an **example**, assuming `order_status_ref` has a unique/primary key `status_code`, appropriate migration permissions, and approved updates. For reference data in production, overwriting labels ad-hoc may violate change management; distinguish governed reference seeds from test fixtures.

### 9.2. Dedicated keys for tests

~~~sql
-- Inside sandbox, use SYN namespace IDs.
INSERT INTO test_orders (
  tenant_ref, order_ref, status, created_at
)
VALUES (
  'SYN-TENANT-A', 'SYN-A-ORDER-001', 'CREATED',
  TIMESTAMPTZ '2026-01-01T00:00:00Z'
)
ON CONFLICT (tenant_ref, order_ref)
DO NOTHING;
~~~

**DO NOTHING** can mask mismatches if an existing record with the same key has stale data differing from expectations. Strict seed tests should therefore **assert effective row values, fail on drift, or reset the environment**. Do not treat "no SQL error" as proof that the fixture is correct.

### 9.3. Idempotent does not mean side-effect-free

Seeding may emit events, send emails, create files, call webhooks, or fire triggers. Re-running the same row does not guarantee **notifications/external side effects** will not repeat. Outbox suppression/mock integrations or appropriate lifecycle guards are needed.

## 10. Test isolation and parallel execution

Multiple test jobs may share a database or schema, causing collisions and increasing cross-tenant exposure risk.

### 10.1. Isolation options

| Approach | Advantages | Limitations |
| --- | --- | --- |
| In-memory DB per test | Fast, easy to reset | Differs from production DB semantics |
| Testcontainers DB per suite/job | Isolates near-real engine/config | Requires resource/runtime management |
| Schema per test worker | Lower overhead than per-DB | Complex cleanup and privilege boundaries |
| Transaction rollback | Good for synchronous/DB-only tests | Does not roll back external events/services |
| Tenant namespace per suite | Avoids key collisions | Does not replace DB auth isolation |
| Clean test DB snapshot | Fast initialization | Snapshot must be synthetic/reviewed |
| Shared staging DB | Convenient across teams | Stale data, races, leaked privileges/copies |
| Dedicated performance DB | Isolates high volume | Separate cost, lifecycle/backup |

### 10.2. Fixture identity must include scope

~~~text
SYN-<suite>-<worker>-<tenant>-<scenario>-<sequence>
~~~

In real code, enforce format/length/key constraints and avoid overly long IDs. If tests run in parallel while every job uses the exact same hardcoded `orderRef`, one job's cleanup can delete another job's data.

### 10.3. Cleanup by ownership, not blind full-table DELETE

A test should carry a **testRunRef/namespace** to delete only records it created, inside a controlled environment. Never run **DELETE FROM users** or blindly `TRUNCATE` a shared production-like table. Check foreign keys, holds, service state, and permissions before destructive cleanup.

### 10.4. Transaction rollback does not undo external side effects

A database rollback does not automatically delete **Kafka events, object storage files, caches, provider emails/SMS, logs, or search indexes**. Integration tests require mock/test-sink isolation and per-target cleanup.

## 11. Negative tests: Creating enough data to catch authorization bugs

Seed minimization must **preserve the sharpness of security tests**. A fixture with only one actor and one tenant cannot prove cross-tenant access prevention.

### 11.1. Minimal authorization matrix

| Actor | Tenant | Asset | Expected permission |
| --- | --- | --- | --- |
| SYN-ACTOR-A | SYN-A | SYN-A-ORDER-001 | ALLOW_STATUS |
| SYN-ACTOR-A | SYN-A | SYN-A-ORDER-002 | DENY_UNASSIGNED if required by use case |
| SYN-ACTOR-A | SYN-B | SYN-B-ORDER-001 | DENY_CROSS_TENANT |
| SYN-ACTOR-B | SYN-B | SYN-B-ORDER-001 | ALLOW_STATUS |
| SYN-SUPPORT-REVIEWER | Scoped case | SYN-A-ORDER-001 | ALLOW_CASE_PROJECTION |
| SYN-ANONYMOUS | None | Any private asset | DENY |
| SYN-REVOKED-ROLE | SYN-A | SYN-A-ORDER-001 | DENY_AFTER_REVOKE |
| SYN-BULK-READER | SYN-A | Entire raw table | DENY_UNAPPROVED_BULK |

### 11.2. Using the same local resource ID to catch missing tenant predicates

~~~text
tenant A: order_ref = 001
tenant B: order_ref = 001

Expected:
  GET /orders/001 as A  -> order A only
  GET /orders/001 as B  -> order B only
  direct API with tenant=B while actor=A -> DENY
~~~

If tests only generate globally unique IDs, a query missing a tenant `WHERE` clause may **still pass by accident**. Deliberately creating collisions is an example of **small data, strong testing**.

### 11.3. Testing masking, labeling, and exports

Seeds should include **fictitious labels and field categories** to test policies without real PII. For example, a restricted-case synthetic `documentRef` and fake free text containing the marker **SYN-SENSITIVE-MARKER** verify output masking without real names/addresses.

### 11.4. Testing bypass paths

Test **UI/API, direct SQL view/table grants, scheduled exports, bulk endpoints, Kafka consumers, document gateways, caches, and restores** per use case. A small fixture graph traversing these paths can be used instead of copying production.

## 12. Minimal SQL schema and seed for a logistics scenario

The example below uses **PostgreSQL** syntax in a sandbox. It illustrates the tenant–order–shipment relationship and an ultra-minimal dataset. **Do not run in production** or databases holding real data; the SQL serves instructional purposes, not a complete migration.

### 12.1. Test tables with composite keys

~~~sql
CREATE TABLE test_tenants (
    tenant_ref TEXT PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE test_orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref),
    FOREIGN KEY (tenant_ref)
        REFERENCES test_tenants(tenant_ref)
);

CREATE TABLE test_shipments (
    tenant_ref TEXT NOT NULL,
    shipment_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    assigned_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_ref, shipment_ref),
    FOREIGN KEY (tenant_ref, order_ref)
        REFERENCES test_orders(tenant_ref, order_ref),
    CHECK (completed_at IS NULL
           OR completed_at >= assigned_at)
);
~~~

### 12.2. A small, purposeful seed

~~~sql
INSERT INTO test_tenants (tenant_ref, display_name) VALUES
('SYN-A', 'Synthetic Tenant A'),
('SYN-B', 'Synthetic Tenant B');

-- Same local orderRef to catch queries missing tenant scope.
INSERT INTO test_orders (
    tenant_ref, order_ref, status, created_at
) VALUES
('SYN-A', 'ORDER-001', 'DELIVERED',
 TIMESTAMPTZ '2026-01-01T00:00:00Z'),
('SYN-B', 'ORDER-001', 'CREATED',
 TIMESTAMPTZ '2026-01-01T00:10:00Z');

INSERT INTO test_shipments (
    tenant_ref, shipment_ref, order_ref,
    assigned_at, completed_at
) VALUES
('SYN-A', 'SHIP-001', 'ORDER-001',
 TIMESTAMPTZ '2026-01-01T00:05:00Z',
 TIMESTAMPTZ '2026-01-01T00:20:00Z'),
('SYN-B', 'SHIP-001', 'ORDER-001',
 TIMESTAMPTZ '2026-01-01T00:15:00Z', NULL);
~~~

All tables carry the **test_** prefix in this example; a real organization can test the actual app schema using an isolated DB and factory without creating separate prefixed schemas just to follow the tutorial. The goal is **data and privilege isolation**, not decorative naming.

### 12.3. Query verifying tenant FK

~~~sql
SELECT s.tenant_ref, s.shipment_ref
FROM test_shipments AS s
LEFT JOIN test_orders AS o
  ON o.tenant_ref = s.tenant_ref
 AND o.order_ref = s.order_ref
WHERE o.order_ref IS NULL;
~~~

With valid fixtures and enforced FKs, **0 rows** are expected. In negative tests, attempt inserting a cross-tenant shipment and assert the database/API rejects it; never drop FKs just to make seeding easier.

### 12.4. Verifying the intended scenario

~~~sql
SELECT tenant_ref, order_ref, status
FROM test_orders
WHERE order_ref = 'ORDER-001'
ORDER BY tenant_ref;
~~~

Expected result: **two rows belonging to two different tenants**. Business queries returning results to actor A must enforce reliable authorization to return only A's row, rather than relying solely on `orderRef`.

## 13. Reference seeds vs. demo/test seeds in migrations

A project may use Flyway or Liquibase for schemas and reference data. The key is distinguishing:

- **Schema migration:** defines tables, constraints, indexes.
- **Approved reference data migration:** enums/lookups needed by production, with owner/change control.
- **Test/demo seed:** fictitious users, fake orders, invalid cases, performance rows; **must never auto-run in production**.
- **One-off backfill:** planned transformation of business data; do not call it a "test seed".
- **Repair script:** reviewed fix for real data, never mixed with local fixtures.

### 13.1. Illustrative resource tree

~~~text
src/main/resources/db/migration/
  V1__create_domain_schema.sql
  V2__approved_reference_codes.sql

src/test/resources/seed/
  small_authorization_fixture.sql
  order_state_machine_fixture.sql
  retention_hold_fixture.sql

src/test/java/.../
  SyntheticOrderFactory.java
  OrderStatusRepositoryIT.java

separate-perf-fixtures/
  workload_specification.yml
~~~

This is only an **organizational model**; do not create these files in the workspace. What must be avoided is dropping **V3__insert_demo_customers.sql** into the production migration location scanned by the default runner.

### 13.2. Renaming alone is not protection

A migration named "test" included in the production changelog can still execute. Real protection requires **build/deploy configuration, allowed resource locations, database identity, environment checks, secret/connection isolation, and pipeline policies**.

### 13.3. Reference data also needs idempotency and governance

Updating reference lookups can affect real data; use versioned migrations and testing, avoiding on-start scripts that silently overwrite production modifications outside change control. Maintain owners and rollback strategies for config seeds.

### 13.4. A fixture changing with business rules

If delivery status adds `RETURNED`, test fixtures may update schema/scenario versions. Never alter a production reference table with a fixture just to make tests pass. **Schema truth and test assumptions must be updated explicitly**, backed by CI regression.

## 14. Spring Boot: Bounded factory for fictitious data

A typed factory separates synthetic fixtures from ORM entities and prevents accidentally introducing real PII into tests. The Java 17 example below **does not connect to a database, makes no network calls, and generates no real contacts**:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;

public final class MinimalOrderFixtureFactory {
    public record OrderSeed(
            String tenantRef,
            String orderRef,
            String status,
            Instant createdAt) {}

    private static final String[] STATUSES = {
        "CREATED", "ASSIGNED", "DELIVERED", "CANCELLED"
    };

    public List<OrderSeed> generate(
            String tenantRef, int count, long seed, Clock clock) {
        if (tenantRef == null ||
                !tenantRef.matches("SYN-[A-Z0-9-]{1,24}")) {
            throw new IllegalArgumentException(
                "Synthetic tenantRef required");
        }
        if (count < 1 || count > 5000) {
            throw new IllegalArgumentException(
                "Seed row budget exceeded");
        }
        if (clock == null) {
            throw new IllegalArgumentException(
                "Clock required");
        }

        var random = new SplittableRandom(seed);
        var list = new ArrayList<OrderSeed>(count);
        Instant base = clock.instant();
        for (int index = 0; index < count; index++) {
            String ref = tenantRef + "-ORDER-" +
                    String.format("%06d", index);
            String status = STATUSES[
                    random.nextInt(STATUSES.length)];
            list.add(new OrderSeed(
                    tenantRef,
                    ref,
                    status,
                    base.plusSeconds(index * 60L)));
        }
        return List.copyOf(list);
    }
}
~~~

### 14.1. Deliberate design choices

- **The record has only four fields**; no name, phone, address, note, or token.
- **SYN-** namespace identifies test-only references, not authentication.
- **count <= 5000** is an example budget, not a universal limit for every system.
- **Clock** injection enables deterministic test time.
- **SplittableRandom** suits simulation, **not** cryptographic secrets.
- Dedicated cases can be generated instead of random statuses for tests needing precise expected states.
- Generates no side effects like emails/SMS/webhooks.

### 14.2. Factories do not replace DB constraints

A Java generator can return a type-valid list, yet the database still needs **PK/FK, row policies, tenant ownership, and uniqueness**. Integration tests must insert via repositories/DAOs in transactions, assert database outcomes, and clean up.

### 14.3. Do not use overly simplistic fake data for every test

A factory with only 4 statuses and no nulls will not catch timezone, Unicode, empty-field, or malformed-input bugs. Provide **named scenario builders** for boundary/negative tests, rather than cranking up random data until a bug is hit by luck.

### 14.4. Java code is illustrative

When compiling, use the project's exact Java version/dependencies; **do not run tests/builds at STEP 4**. Later, dedicated technical QA can verify compilation, threading, and business semantics.

## 15. Blocking accidental seed execution in production across multiple layers

A Spring profile configuration is convenient, yet **must not be treated as the sole security boundary**. Someone could launch the production app with the demo profile or mis-copy config into a pipeline.

### 15.1. Configuration usable as one layer

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("synthetic-test")
public class SyntheticTestFixtureConfiguration {
    @Bean
    MinimalOrderFixtureFactory minimalOrderFixtureFactory() {
        return new MinimalOrderFixtureFactory();
    }
}
~~~

This example only creates a **factory bean**, without auto-inserting into a database. More importantly: **the production runtime lacks the dependencies/permissions needed to load demo seeds**, and the deployment pipeline forbids enabling the `synthetic-test` profile in production.

### 15.2. Essential guardrails

1. CI/CD **allowlists environments** permitted to seed.
2. Use only **ephemeral/test database credentials** without production permissions.
3. Verify **database target identity** from trusted config/deployment metadata; never trust a DB name containing "dev".
4. Block network egress to live SMS/email/payment/partner endpoints.
5. Configure least-privilege database IAM/roles; never use admin during runtime seeding.
6. Log **approved fixtureSetRef, version, rowBudget, scopeRef** to audit.
7. Require explicit opt-in for large seeds/destructive resets.
8. Run negative deployment tests: prod environments reject seed activation.
9. Separate test-only migrations from the production migration discovery path.
10. Prevent fallbacks: if a seed guard fails, **halt**, never fall back to the production database or escalate privileges.
11. Block production secret usage via secret scoping and environment-specific credentials.
12. Periodically check local/staging DBs for remaining real data, regardless of environment name.

### 15.3. Never grant admin privileges when seeding fails

If an `INSERT` fails with permission denied, check the expected DB role/schema and migration contract. **Never use superuser or production KMS keys just to make tests pass faster**; doing so can turn a test into unauthorized access.

### 15.4. Separate permissions for loading data vs. using data

A seed-loader service account may need `INSERT/DELETE` in an isolated test DB, while the app reader only needs `SELECT` through views. Do not share one admin credential across test runners, applications, dashboards, and partners.

## 16. Testcontainers, ephemeral databases, and cleanup

**Ephemeral environments** shrink lifetime and unintended sharing. Testcontainers is one way to spin up isolated databases/containers during testing, but **volumes, logs, images, CI caching, and networks** must also be considered.

### 16.1. Recommended testing architecture

~~~mermaid
flowchart TD
    A[Test suite + synthetic manifest] --> B[Isolated DB/container]
    B --> C[Apply schema migrations]
    C --> D[Load minimal test-only fixtures]
    D --> E[Run app + negative/positive tests]
    E --> F[Assertions + safe evidence]
    F --> G[Scoped cleanup / container teardown]
    G --> H[Verify no persistent volume or exports]
    I[CI environment allowlist] --> B
    J[No-live-outbound policy] --> E
~~~

### 16.2. Per test method vs. per test suite

- Per-method DB provides maximum isolation but high startup cost.
- Per-suite container balances performance and isolation, requiring fixture resets.
- Per-job isolated DB prevents parallel test runs from interfering with each other.
- Shared integration environments consume fewer resources yet suffer from **persistent data, access drift, and cleanup complexity**.

Choose based on **risk, data categories, concurrency, and cost**, not speed alone.

### 16.3. Rollbacks do not delete external artifacts

A `@Transactional` test rollback may clean the database, yet emitted Kafka records, uploaded PDF objects, sent test emails, and trace metadata remain. **Mocks/test-sinks + per-target cleanup** are part of fixture design.

### 16.4. Container logs and CI artifacts

When tests fail, frameworks may upload **DB stdout/stderr, SQL logs, screenshots, network traces, or full requests/responses**. These are also data copies. Even with completely fake fixtures, avoid real secrets; when using real-source exceptions, strictly limit artifact access/retention.

### 16.5. Do not treat every database container as production-equivalent

A DB image with differing versions/extensions/configurations can yield incorrect semantics (JSONB, collation, RLS, timezones). Pick engine/version per test goal and review; never inflate data size just to compensate for DB differences.

## 17. Which tests need small data, and which need large data?

| Test type | Preferred seed set | When to increase volume? |
| --- | --- | --- |
| Unit/validation | 0–a few in-memory objects | Rarely needed |
| REST/controller auth | A few actors, roles, resources | When testing pagination/bulk |
| Repository FK | A few rows and invalid references | When testing query plans |
| Multi-tenant isolation | 2–3 synthetic tenants | Tenant scaling/partitioning |
| Workflow/idempotency | 1–3 aggregates and ordered events | Burst/race/load |
| Retention/deletion | Active/expired/held/corrected | Purge throughput tests |
| Schema migration | Old/new fields and edge cases | Large-table migration benchmarks |
| Performance/load | Many synthetic rows/events | When measuring throughput/P95 |
| Analytics | Representative join + distribution scenarios | When checking realistic skew |
| AI evaluation | Fictitious prompts/docs/features | When tasks require large reviewed datasets |
| Disaster recovery | Approved synthetic snapshots | When recovery time/size must be modeled |

Counts are **illustrative guidelines**, not rigid standards. Seed size depends on actual queries, constraints, and coverage. Every volume increase must have a **row/byte/time budget and owner**.

### 17.1. Performance tests do not mean using production dumps

100,000–1,000,000 synthetic records can be generated from modeled patterns **without copying names/phones/addresses**. Match target distributions: skew, peaks, retries, payload sizes, and query joins. Document whether statistical assumptions are synthetic or drawn from approved aggregates.

### 17.2. Data realism is a use-case decision

A UI test only needs fake states and labels. A forecasting model may need correlations/time-series; if real data is needed to learn distributions, that is a **separate workflow with privacy review**, not an excuse for every CI test.

## 18. Seeds for security tests: Permissions and field classification

A good security test seed covers **actor, resource, purpose, policy, classification, lifecycle, and expected decision**.

### 18.1. Separate cases for each failure mode

~~~text
AUTHZ-001:
  actor=A, asset=A1, purpose=status_lookup
  expect=ALLOW_MINIMAL_PROJECTION

AUTHZ-002:
  actor=A, asset=B1, purpose=status_lookup
  expect=DENY_CROSS_TENANT

MASK-001:
  actor=support, asset=A1, field=recipientPhone
  expect=MASKED_OR_OMITTED_BY_POLICY

EXPORT-001:
  actor=report_view_only, action=BULK_EXPORT
  expect=DENY_WITHOUT_APPROVAL

RET-001:
  asset=expired_with_hold
  action=DELETE
  expect=BLOCKED_BY_HOLD

LOG-001:
  exception=synthetic_sensitive_marker
  expect=NO_RAW_MARKER_IN_TELEMETRY
~~~

### 18.2. Testing classifiers does not need real PII

To test a scanner detecting email patterns, use **synthetic reserved examples** and safe markers; do not put real addresses into logs/tickets. On false positives, tests should distinguish **pattern-based matches** from **real individuals**.

### 18.3. Negative cases must be isolated

A fixture intentionally violating FKs, duplicating orders, or using malformed schemas should carry `fixtureKind=NEGATIVE_TEST` and an expected failure. Never load it into demo analytics where it might be misreported as broken "real" data.

### 18.4. Security tests do not replace production audits

Passing with synthetic tenant A/B proves **that specific test path** behaves properly; it does not prove every production role, app route, data source, and connector is immune to bypass. Continue separate role/grant reviews and safe monitoring.

## 19. Free-text seeds, locales, Unicode, and tricky inputs

Many bugs stem from text/formatting rather than record volume. Synthetic fixtures include:

- Empty strings, whitespace, or NULL.
- Fictitious names with Vietnamese diacritics, quotes, combining characters.
- Emojis, supplementary Unicode code points.
- Boundary lengths: exact max, exceeding max.
- Leading/trailing spaces, multi-line text, tabs, newlines.
- JSON with escaped quotes or unexpected keys.
- Text containing SQL injection probes **without real data**.
- HTML/script injection probes in sandbox UIs.
- Timestamps with timezone offsets and DST boundaries.
- Locale-specific currency/decimal formats.
- PDF filenames with Unicode and path separators.
- Deliberate non-printable characters to test validators.

### 19.1. Use fictitious text, do not copy real customer wording

A production support ticket can contain health/financial/contact info in unstructured prose. To test search/summarization, use **structured fictitious scenarios**, rather than copying a real sentence and swapping one word.

### 19.2. Testing encoding differs from testing privacy

A field with Vietnamese characters needs UTF-8 and normalization testing. It does not need **real people's names** to achieve that. Object names/synthetic labels such as "Đơn hàng số giả định" or "Khu vực thử nghiệm" work well.

### 19.3. Avoid live-looking contact values

Some faker generators create syntactically valid phone numbers that happen to belong to real people. **No-live-outbound** and reserved/test allocations matter more than prefix-detecting regexes alone.

## 20. File-based test data: PDFs, images, OCR, audio, and object storage

Files can carry data outside DB columns:

| Type | Sufficient synthetic content | Risks to check |
| --- | --- | --- |
| Delivery PDF | Fake form, SYN code, no real PII | Text layer, metadata, attachments, QR |
| Image upload | Fake image, crop/blur/rotation faults | EXIF/GPS, thumbnails, faces/license plates |
| OCR test | Fake text and expected extracted fields | Hidden real text from copied samples |
| Audio test | TTS or authorized fake data | Real voices/names, transcription logs |
| CSV import | A few synthetic rows with invalid cases | Signed URLs, spreadsheet metadata |
| ZIP archive | Set of fake files | Zip slip/path traversal, embedded secrets |
| RAG corpus | Fictitious docs and chunk/answer labels | Embeddings/cache, provider retention |
| Support screenshot | Mock UI with safe names | Real account/customer data captured in screenshot |
| Browser fixture | Safe URLs/routes/forms | Session cookies, auth tokens, query secrets |

### 20.1. A visually redacted PDF is not necessarily clean

A PDF can still hold **text layers, annotations, form fields, embedded files, and metadata**. An image can hold EXIF or thumbnails. Inspect bytes and derivatives, not just the visual preview.

### 20.2. ObjectRef is an information discovery capability

A test seed that only needs to know a PDF exists can use **SYN-DOC-REF** without embedding a pre-signed URL. If testing a signed URL flow, create an **ephemeral test object and sandbox token**, never hardcoding production buckets/keys.

### 20.3. AI-generated fixtures still need review

An LLM can generate free text or demo documents, yet does not guarantee it avoids reproducing real details or sending prompts to a provider. Prefer **local templates and source-free generation** when sufficient, especially for rule-expressible tests.

## 21. Migrations: Testing legacy states without copying production

Schema migrations may require legacy-like records to test **nullability, renamed columns, indexes, backward compatibility, and data conversions**.

### 21.1. Synthetic migration fixture

~~~text
Schema V1:
  order_ref, status_text, created_timestamp

Synthetic rows:
  - status="delivered", timestamp valid
  - status="cancelled", null optional reason
  - status="unknown", expected quarantine/mapping error
  - duplicate order_ref in different tenant scopes
  - long Unicode note in permitted test field

Migration V2:
  normalize status enum
  add tenant composite key
  add status_version
  separate sensitive notes
~~~

### 21.2. Required checks

- Old schema can be built from an approved migration artifact.
- Fixtures cover expected old variations and boundaries.
- New schema constraints/foreign keys enforce properly.
- Data transformations follow business rules without losing needed data.
- Unsupported/ambiguous legacy values are not silently coerced into wrong raw defaults.
- Rollback/forward-only constraints are documented appropriately.
- Migration execution identity holds only necessary permissions.
- Schema/data logs do not dump raw records.
- SQL scripts are reviewed before running in production.

### 21.3. Real-world corner cases do not require real rows

A production bug caused by an `orderRef` containing a hyphen can be reproduced with **SYN-ORDER-WITH-HYPHEN**, without copying a full production record. Put only **bug shape, boundary, and expected result** into the test case.

## 22. Seed governance: Manifest, provenance, and ownership

A **seed manifest** clarifies why a dataset exists and when it must be cleaned up.

~~~json
{
  "fixtureSetRef": "SYN-DELIVERY-INTEGRATION-V4",
  "ownerRef": "DELIVERY-QA-OWNER",
  "purposeRef": "integration_authorization_and_lifecycle",
  "sourceDataUsed": false,
  "sourceRefs": [],
  "generatorRef": "MINIMAL-ORDER-FACTORY-V2",
  "schemaRef": "DELIVERY-TEST-SCHEMA-V3",
  "approvedEnvironments": ["CI-EPHEMERAL", "LOCAL-SANDBOX"],
  "tenantRefs": ["SYN-A", "SYN-B"],
  "rowBudget": 30,
  "byteBudgetRef": "SMALL-FIXTURE-BUDGET",
  "outboundIntegrationPolicyRef": "NO-LIVE-CONTACT",
  "expectedScenarios": [
    "ALLOWED_STATUS",
    "CROSS_TENANT_DENIED",
    "STALE_EVENT_IGNORED",
    "RETENTION_HOLD_BLOCKS_DELETE"
  ],
  "dataClassificationDecisionRef": "SYN-FIXTURE-CLASS-V2",
  "cleanupPolicyRef": "CI-EPHEMERAL-LIFECYCLE",
  "approvalRef": "SEED-APPROVAL-DEMO"
}
~~~

This manifest is a **mock sample**; it does not prove clean provenance if the generator actually reads production. Verify lineage through bounded reviews of code/DB connections/deployment logs.

### 22.1. Provenance of each asset

- Seed specification/factory code.
- Input aggregates/statistical profiles if any.
- Source/owner approval when real data is used.
- Generator version, seed, schema/contract version.
- Environment, `testRunRef`, `createdAt`, `expiresAt`.
- Classification/purpose/recipient and permissions.
- Generated files, DB snapshots, message events, search indexes.
- Disposal/verification evidence for each tracked copy.

### 22.2. Test datasets are not Public by default

A synthetic file can contain **internal schemas, business logic, security test cases, or fake credentials that could be misused**, so classification must rest on content/risk and use case. If seeded data comes from a model trained on production, perform a separate risk evaluation before sharing.

### 22.3. Purpose-based retention

CI ephemeral data has a different lifecycle from a golden regression corpus or performance baseline. Do not invent one fixed day count for everything; record **policyRef, owner, review due, and copy scope** so expired test data is disposed of properly.

## 23. Production-derived seeds: Exceptions requiring control

Sometimes a bug is hard to reproduce with synthetic data: rare distributions, unpredictable encodings, complex historical transactions. When a production-derived subset is needed, it is a **data processing and sharing activity requiring separate review**, never an automatic "QA gets to use the DB".

### 23.1. Exception process

1. Describe the bug/test goal and prove synthetic alternatives are insufficient.
2. Identify the source owner, data categories, purpose, and required records/columns.
3. Verify processing conditions, contracts, permissions, and retention/holds.
4. Minimize **fields, rows, time range, and precision** before export.
5. Prefer executing transformations **inside an approved restricted environment**.
6. Apply appropriate pseudonymization/masking/tokenization/synthetic transformation; do not arbitrarily call it anonymous.
7. Scan free text, files/metadata, and unique/rare combinations.
8. Assess re-identification, membership/attribute inference risks where appropriate.
9. Transfer only into approved environments/networks/recipients; never commit to Git.
10. Record lineage, classification, expiry, and per-target disposal.
11. Block outbound contacts/production credentials during tests.
12. Once testing finishes, clean up copies and record results with explicit `UNKNOWN` statuses.

### 23.2. Masking only direct identifiers is rarely enough

Keeping **exact timestamps, payment amounts, geolocation, detailed notes, order sequences, or document OCR** can expose individuals even when phone/name are replaced. A pseudonymous identifier can also link back to the source if mappings or auxiliary data exist.

### 23.3. Sampling is not privacy by itself

Selecting 1% of production rows still yields real records; if a rare subgroup is picked, linkage risk can be high. Likewise, a fixed random seed does not prevent memorization. Use appropriate threat models and evidence.

### 23.4. Do not extend exceptions indefinitely

An exception for bug `BUG-123` does not automatically authorize the team to use the data for AI training, vendor demos, or every future sprint. Whenever purpose, recipient, or duration changes, **re-review**.

## 24. Synthetic data vs. privacy guarantees: Do not call fake harmless

Rule-based data built purely from fictitious values greatly reduces production dependency. Synthetic data generated by a model trained on real sources can **memorize or reproduce nearly verbatim records**.

### 24.1. What to verify if a generator learns from a real source

- Exact/near duplicates between outputs and the training source.
- Unique combinations/rare scenarios.
- Model memorization across multiple samples/queries.
- Membership inference/attribute inference under the threat model.
- Whether free text copied names, addresses, or private documents.
- Generator weights/checkpoints, training logs, prompts, and provider copies.
- Fairness/utility and subgroup behavior per purpose.
- Retention/deletion of training sources and model lifecycle.

### 24.2. Differential privacy does not mean "arbitrary noise"

If a tool claims DP, verify **privacy unit, adjacency, epsilon/delta, mechanism, clipping/contribution bounds, composition/accounting, and the entire pipeline** per version. DP carries a utility trade-off; do not shoehorn it into a simple test just to claim a test fixture is "anonymized".

### 24.3. Evaluate by recipient

A dataset may be low-risk enough for **restricted CI** yet fail for **public demo/vendor export**. "Generated synthetic" describes origin; **approved release** is a decision by purpose/recipient/contract requiring separate evidence and authority.

## 25. Seed lifecycle: Generation, usage, cleanup, and verification

A fixture has its own lifecycle, even when completely fictitious. Once loaded, tests can create **DB rows, index entries, materialized views, logs, traces, event topics, object storage files, CI artifacts, and backups**.

~~~mermaid
flowchart TD
    A[Approved test purpose and scenario] --> B[Minimal seed specification]
    B --> C[Isolated environment preflight]
    C --> D[Generate/load synthetic fixtures]
    D --> E[Validate constraints and authorization]
    E --> F[Execute tests]
    F --> G[Collect safe evidence]
    G --> H[Cleanup affected targets]
    H --> I[Verify cleanup and close]
    C --> J{Preflight denied?}
    J -->|Yes| K[Do not write seed; report blocker]
    F --> L[Retry / DLQ / external artifacts]
    L --> H
~~~

### 25.1. Separating lifecycle states

| State | Meaning | Must not infer |
| --- | --- | --- |
| SPECIFIED | Has use case and seed contract | Data is created or safe |
| APPROVED | Owner/policy permits within scope | Target database is correct |
| PREFLIGHT_VERIFIED | Environment and permissions verified | Seed has written successfully |
| GENERATED | Files/objects generated | Schema/domain is valid |
| LOADED | Data inserted | Coverage is sufficient |
| TESTED | Tests executed | All side copies are deleted |
| CLEANUP_REQUESTED | Deletion requested | All targets finished deleting |
| CLEANUP_APPLIED | One target reported handling | Backups/CI artifacts cleaned automatically |
| VERIFIED_DISPOSED | Target inspected within scope | Zero unknown copies outside inventory |
| PARTIAL/UNKNOWN | Missing results or evidence | Everything can be declared clean |

### 25.2. Cleanup must account for side effects

A test emitting an event from a DB trigger to a broker may delete the table row while **the event stays in the topic/DLQ**. If a test uploads a file to an object store, delete **file/object versions, derivatives/caches, and test buckets** per policy. If logs are written, avoid raw payloads and purge/govern per telemetry retention.

### 25.3. Reusing environments has a cost

A staging DB living for months across hundreds of seed runs can turn into a source of **orphan data and test credentials**. Set **timeboxes/owners, namespaces, cleanup triggers, periodic inventories, and rights reviews**; no single fixed retention window fits every test type.

### 25.4. Backups and restores

Snapshots of a test environment can contain **production-derived exception samples, tokens, or revoked data**. Restores must check **current classification, access decisions, deletion/hold ledgers, and network endpoints** before serving or exporting. A snapshot named "synthetic" does not prove it lacks real data.

## 26. Distinguishing seed deletion from business data deletion

In dev/testing environments, the following actions can be confused:

- **Reset test namespace:** deletes fixtures belonging to a test run, recreating the synthetic baseline.
- **Rollback DB transaction:** reverts writes inside the transaction without touching provider side effects.
- **Delete generated object:** deletes one file at a storage target.
- **Expire CI artifact:** releases logs/reports/snapshots per lifecycle.
- **Revoke recipient access:** stops further reads without deleting previously downloaded copies.
- **Purge test dataset:** handles the database and known downstream copies.
- **Delete production record under policy:** real-data workflow with separate owners, holds, and obligations.
- **Crypto-erasure:** destroys decryption capability per key graph without automatically deleting plaintext/copies.
- **DB reinitialize:** broad action that can destroy other data if targeted wrongly.

### 26.1. Do not mix destructive commands into shared test setups

A test script starting with **DROP SCHEMA public CASCADE** or deleting all users is risky if run against the wrong environment. Prefer a **test-created ephemeral database** or deletion scoped by **testRunRef/namespace**, with preflight checks verifying database identity, owner, and expected row count.

### 26.2. Preservation holds

If a production-derived exception carries a lawful preservation hold, do not blindly delete held data; however, a hold does not automatically grant permission to use that data in every new test. Separate the **evidence vault** from shared seed databases, controlling purpose and expiry.

### 26.3. Never use data deletion to bypass test failures

When a test fails due to an FK constraint or insufficient role permissions, fix the **seed contract, fixture graph, or application logic**; never randomly delete failing rows and treat the scenario as passed. Preserve failure results with safe metadata for investigators.

## 27. CI/CD, secret management, and preventing real side effects

CI typically runs many services, databases, brokers, and providers. Seed data minimization must include **reducing the chance of fixtures interacting with real environments**, not just lowering row counts.

### 27.1. Control plane for testing

| Control | Objective |
| --- | --- |
| Test-only DB user | No access path to production tables |
| Environment-scoped secrets | Never use production API keys in CI fixtures |
| Default-deny network egress | Never call live payment/email/SMS/vendors |
| Test mail sink | Prevent sending emails to the real world |
| SMS/payment mocks/sandboxes | Avoid contacting real recipients or processing real payments |
| Synthetic object buckets | Avoid writing production evidence |
| Separate broker namespaces | Never publish to production topics |
| Separate cloud projects/accounts | Limit blast radius when scripts fail |
| CI resource quotas | Prevent oversized seeds or excessive files |
| Artifact retention | Avoid retaining raw test DB dumps beyond purpose |
| Least-privilege service accounts | Reporting tests do not need database owner privileges |
| Env preflight assertions | Reject if target is outside the allowlist |
| Deployment policy | Production does not enable seed-loader capability |
| Approval for destructive/bulk tests | Restrict resets and large loads |
| Metadata-only audit | Know actor/fixture version/testRun without raw PII |

### 27.2. An example CI rule

~~~text
IF target_environment NOT IN allowed_test_environments:
  DENY seed execution

IF db_identity_has_production_access:
  DENY seed execution

IF fixture.sourceDataUsed == true AND approval_missing:
  QUARANTINE and require review

IF requested_row_count > approved_budget:
  DENY or require performance-suite approval

IF outbound_mail_sms_payment != sandbox_or_mock:
  DENY test workload activation

AFTER test:
  verify targeted DB/files/messages/artifacts cleanup
  record per-target outcomes
~~~

This is **pseudo policy logic**, not a complete CI pipeline. Real enforcement requires **IAM/network policies, signed deployment identities, database permissions, and tests**; an environment variable named `TEST=true` is insufficient.

### 27.3. Do not store secrets in SQL seeds

A SQL file containing **INSERT INTO users(password='admin123')** can be copied into Git, docs, and logs. If password authentication must be tested, generate sandbox-appropriate test credentials via a **test secret fixture** that is short-lived/unusable outside the environment, never hardcoding production-like credentials.

### 27.4. Test pipelines must restrict outputs

When builds fail, do not automatically upload entire database dumps or raw requests/responses into default artifacts. Use **result codes, fixtureRef, safe SQL fingerprints, traceRef, assertion summaries**, and restricted diagnostics when needed.

## 28. Events, messaging, and seed minimization

A DB seed often triggers applications to emit events via **outbox, CDC, Kafka, RabbitMQ, SNS/SQS, webhooks**, or search indexing. One small record can spawn multiple downstream copies.

### 28.1. Data inside events must also be minimal

~~~json
{
  "eventType": "SyntheticOrderStatusChanged",
  "eventRef": "SYN-EVT-041",
  "orderRef": "SYN-A-ORDER-001",
  "status": "DELIVERED",
  "statusVersion": 3,
  "syntheticTestRunRef": "SYN-RUN-A"
}
~~~

Never stuff full `CustomerEntity` objects, addresses, phones, raw PDFs, or bearer URLs into events. For test event payloads, inspect **actual bytes of body, keys, and headers**, not only DTO classes. `syntheticTestRunRef` is internal metadata; it should not be emitted to external partners.

### 28.2. Broker isolation

- Dedicated test topics/namespaces, no production consumers.
- Per-workload producer/consumer identities.
- Explicit TTL/retention for topics, retries, and DLQs.
- Never use PII/contacts as partition keys or baggage.
- Do not assume fake events carry zero risk, as they can contain **test tokens** or internal schemas.
- Replays check **current source scope, deletion/revocation, idempotency, and side effects**.
- Clean up outbox/inbox/DLQ/caches as appropriate.

### 28.3. Testing retries and idempotency with small fixtures

To test at-least-once delivery, **one fixed eventId emitted twice, one stale version, and one consumer state** usually suffice. Millions of production events are unnecessary. Only separate performance benchmarks scale up volume and consider statistical skew.

### 28.4. Prevent test replays from sending real notifications

If a test rebuilds a projection, workers must not send new SMS/emails. Use a **replay mode with controlled side effects**, fake providers, and appropriate recipient permissions.

## 29. Logging, telemetry, and DLP in test environments

Do not treat test logs as safer than production. Logs may be shipped to **SaaS observability**, artifact servers, or chat tickets with broad permissions.

### 29.1. What commonly leaks by accident

- Raw SQL bind parameters and query results.
- Full request/response bodies during API tests.
- Exceptions containing user-supplied text.
- Complete JSON fixtures or ORM entity graphs.
- Authentication tokens/cookies of test accounts.
- Signed URLs to test buckets, which can act as bearer capabilities.
- File paths containing real tenant/customer IDs.
- UI test screenshots/videos captured against a production snapshot.
- Network traces/cURL commands carrying credentials.
- DLP matched excerpts containing verbatim content.
- AI prompts/completions from document tests.
- OpenTelemetry baggage/MDC with `contactRef` or email.

### 29.2. Metadata-only audit

~~~json
{
  "testRunRef": "SYN-RUN-041",
  "fixtureSetRef": "SYN-DELIVERY-INTEGRATION-V4",
  "environmentRef": "CI-EPHEMERAL",
  "scenarioRef": "AUTHZ-CROSS-TENANT-DENY",
  "operation": "SEED_LOADED",
  "rowCount": 6,
  "resultCode": "SUCCESS",
  "policyVersion": "SEED-MIN-V5"
}
~~~

This is illustrative JSON. There is no phone, email, address, secret, or full production asset path. **`testRunRef` and `fixtureSetRef` can still carry internal metadata**, so audit logs still require access controls and retention.

### 29.3. DLP does not replace source data selection

A scanner can miss free-text PII or fail to parse binary PDFs. Avoid copying production from the start, use schema/fixture contracts, and apply **scanners as a supplementary layer**. When a scanner reads real data, the scanner/provider itself is a processor with scope/retention requiring review.

### 29.4. Do not automatically raise verbosity after failures

If a test fails on JSON parsing, printing the entire raw payload for debugging can break data minimization. Prefer **schema version, field path, error code, correlation ID**, and safe restricted evidence when genuinely needed.

## 30. Policy-as-code for Seed data minimization

The pseudo YAML below expresses policy logic. **It is not a ready-made configuration for verbatim deployment**:

~~~yaml
policy_id: seed_data_minimization
version: 5
moduleRef: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_data_provenance: reject_or_review
  production_clone_for_local_dev: deny
  missing_purpose_or_owner: deny
  unapproved_nonprod_recipient: deny
  seed_loader_active_in_production: deny
  live_email_sms_payment_in_test: deny
  full_entity_logging: forbidden
  unbounded_seed_generation: deny
  missing_cleanup_plan: review

generation:
  prefer:
    - rule_based_source_free_fixtures
    - constraint_based_scenarios
    - reviewed_aggregates_only_when_needed
  require:
    - fixture_set_and_schema_version
    - owner_and_approved_purpose
    - per_suite_row_and_byte_budget
    - synthetic_identity_namespace
    - no_live_contact_destinations
    - no_production_credentials
    - explicit_valid_and_negative_scenarios
    - expected_cleanup_targets
    - repeatable_time_and_version_control

production_derived_exception:
  default: deny
  require:
    - data_owner_approval
    - demonstrated_necessity
    - field_row_time_source_minimization
    - approved_transformation_and_privacy_review
    - isolated_compute_and_egress
    - classification_and_retention
    - copy_inventory_and_disposal
  automatic_public_relabel: forbidden

environment_controls:
  permitted:
    - local_sandbox
    - ci_ephemeral
    - approved_performance_sandbox
  trusted_db_identity_check: required
  test_credentials_without_production_scope: required
  broker_object_storage_namespaces_isolated: true
  outbound_integrations_sandbox_only: true
  destructive_cleanup_requires_target_validation: true

verification:
  - no_unapproved_source_reads
  - only_intended_fields_and_rows
  - fk_and_business_constraints
  - tenant_and_role_negative_tests
  - no_real_contacts_secrets_or_signed_urls
  - idempotency_and_parallel_isolation
  - actual_event_log_file_output_review
  - cleanup_per_target_evidence
  - schema_or_purpose_change_review
~~~

### 30.1. Enforcement points

| Policy | Enforcement point |
| --- | --- |
| No production read | Database IAM/network policy/deploy |
| Environment allowlist | CI/CD and runtime seed loader guard |
| Field/row budget | Fixture factory and schema validators |
| Idempotency | DB PK/unique constraints + test assertions |
| No live contact | Mail/SMS/payment mock and egress policy |
| Test-only credentials | Secret scope and workload identity |
| No raw logs | Logger/APM configuration + tests |
| Synthetic source provenance | Code/source inventory + review |
| Outbound event minimization | Publisher serializer/header tests |
| Cleanup and TTL | Test teardown, DB/object/broker lifecycle |
| Owner/recipient purpose | Catalog/PDP and CI approval gates |
| External AI/provider usage | Egress recipient review and retention |

### 30.2. Valid YAML does not prove an environment is safe

Verify **actual target DBs, network access, secret identities, emitted messages, and cleanup results**. Test code can bypass policy if using admin credentials or an out-of-pipeline setup script.

## 31. Scoped SQL cleanup for generated fixtures

For the **three `test_*` tables** illustrated in section 12, a cleanup can delete **exactly two synthetic tenants** inside a test-only database.

~~~sql
-- DEMO ONLY: Must verify sandbox DB target, approved test namespace,
-- expected row counts and no real records before executing.
BEGIN;

DELETE FROM test_shipments
WHERE tenant_ref IN ('SYN-A', 'SYN-B');

DELETE FROM test_orders
WHERE tenant_ref IN ('SYN-A', 'SYN-B');

DELETE FROM test_tenants
WHERE tenant_ref IN ('SYN-A', 'SYN-B');

COMMIT;
~~~

### 31.1. Do not use DELETE statements as a production pattern

This only illustrates child-before-parent deletion ordering for FKs. In a shared DB, the same `tenantRef` or test namespace might be reused; require **testRunRef/owner binding, verified target identity, expected row counts, transaction isolation, and auditing**. Prefer ephemeral DBs/teardown over manual delete scripts.

### 31.2. Clean up non-database artifacts too

After DB cleanup, verify:

- Synthetic document files and object versions.
- Test broker topics/events/retry/DLQ/inbox/outbox where appropriate.
- Search indices and generated embeddings/chunks.
- Emails sent to test sinks, SMS mock logs.
- CI screenshots, reports, snapshots, local volumes.
- Debug JSON/CSV exports and test archives.
- Config/IAM grants and temporary service tokens.
- Cached projections or materialized views.
- Backups/restore points per lifecycle.

### 31.3. Per-target verification, not a single return code

A `DELETE` statement returning `affectedRowCount = 6` only proves those rows were affected within the DB transaction scope. **It does not automatically prove object stores, backups, SaaS providers, or CI artifacts were deleted**. Record per-target states based on evidence.

## 32. JUnit 5: Testing a small, valid, reproducible seed factory

The example below assumes the `MinimalOrderFixtureFactory` class from section 14 exists on the test classpath, using Java 17 and JUnit Jupiter. Its purpose is verifying **budget compliance, deterministic output, and namespace preservation**. It connects to neither DB nor external providers.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import org.junit.jupiter.api.Test;

class MinimalOrderFixtureFactoryTest {
    private final Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);

    @Test
    void sameInputsProduceSameFixture() {
        var factory = new MinimalOrderFixtureFactory();
        var first = factory.generate(
            "SYN-A", 4, 20261130L, fixedClock);
        var second = factory.generate(
            "SYN-A", 4, 20261130L, fixedClock);

        assertEquals(first, second);
        assertEquals(4, first.size());
        assertTrue(first.stream().allMatch(
            row -> row.tenantRef().equals("SYN-A")));
    }

    @Test
    void keysAreUniqueWithinFixture() {
        var factory = new MinimalOrderFixtureFactory();
        var rows = factory.generate(
            "SYN-A", 20, 42L, fixedClock);

        var refs = new HashSet<String>();
        for (var row : rows) {
            assertTrue(refs.add(row.orderRef()));
            assertTrue(row.orderRef().startsWith("SYN-A-"));
        }
    }

    @Test
    void rejectsInvalidNamespaceAndOversizedSeed() {
        var factory = new MinimalOrderFixtureFactory();

        assertThrows(IllegalArgumentException.class,
            () -> factory.generate(
                "PRODUCTION-TENANT", 3, 1L, fixedClock));

        assertThrows(IllegalArgumentException.class,
            () -> factory.generate(
                "SYN-A", 100_000, 1L, fixedClock));
    }
}
~~~

### 32.1. What unit tests do not yet prove

- Is the database connection target actually a sandbox?
- Are foreign keys and tenant authorization enforced in SQL/API?
- Do events/headers/logs contain data beyond the DTO?
- Does the runtime open outbound networks or production secrets?
- Do the framework and test isolation clean up persistent volumes?
- Have all CI artifacts, backups, and provider caches been handled?

Those checks require separate **integration tests, deployment guards, and per-target evidence**, never inferred from a factory test PASS.

### 32.2. Factories must preserve expected scenarios, not randomize every assertion

A test expecting `DELIVERED` status should not depend on a random enum roll. Build **fixed-scenario builders** and reserve random generators for workload/synthetic variation. If a test flakes, never add longer sleeps or infinite reruns to mask bugs.

### 32.3. Testing data contracts in CI

When a factory changes, snapshot **safe schemas/expected fixture descriptors** and inspect diffs. Never create golden snapshots containing production PII or raw secrets. If a data schema adds a sensitive column, never auto-populate the new field merely because an ORM constructor changed.

## 33. Seed quality and minimization evidence

A minimal seed must be **useful, constraint-valid, free of real data leaks, and cleaned up after the use case**. These four properties should be tested independently.

### 33.1. Layered quality gates

| Gate | Objective | Verification example |
| --- | --- | --- |
| Provenance | No out-of-scope source reads | No production DB access, approved `sourceRefs` |
| Necessity | Every field/row has a reason | Assertion-to-fixture mapping |
| Volume | Within approved budget | Max rows/bytes/files/time window |
| Synthetic identities | No live contact collisions | Placeholder format + no-live gateway |
| Schema | Valid fields/types/enums | JSON/SQL validators |
| FK/constraints | Consistent graph | DB constraints and join probes |
| Security | Has tenant/role negative tests | Cross-tenant deny, bulk deny |
| Determinism | Reproducible per input | Fixed Clock/seed assertions |
| Idempotency | Re-runs do not mis-duplicate | PK/unique and state checks |
| Isolation | Does not affect other tests | Per-job DB/namespace |
| Side effects | Nothing sent outside sandbox | Mock provider/network tests |
| Privacy | No raw secrets/PII/near-copies | DLP, provenance, review |
| Logs/telemetry | No raw source dumps | Safe event/log capture |
| Lifecycle | Complete scoped cleanup | Per-target verification |
| Retention | Not kept indefinitely | Owner, policy, expiry |
| Governance | Current approvals/contracts | Versioned manifest and review |

### 33.2. Minimization score is not just row count

A report can summarize:

~~~json
{
  "reviewRef": "SEED-MIN-REVIEW-DEMO-041",
  "fixtureSetRef": "SYN-DELIVERY-INTEGRATION-V4",
  "sourceDataUsed": false,
  "sourceLineageState": "VERIFIED",
  "requestedRows": 30,
  "actualRows": 24,
  "fieldContractState": "VERIFIED",
  "referentialIntegrityState": "VERIFIED",
  "crossTenantNegativeTests": "PASS",
  "noLiveOutboundState": "VERIFIED",
  "artifactCleanupState": "PENDING",
  "overallState": "PARTIAL"
}
~~~

Numbers and refs are completely fictitious. Never mark **overall VERIFIED** while cleanup/CI artifacts remain pending, even if row counts are under budget and all tests pass.

### 33.3. Privacy evaluation must take no shortcuts

For rule-based source-free fixtures, verifying zero production reads and no live contacts is typically the focus. For production-derived or model-trained data, evaluate **linkability, rare combinations, exact/near duplicates, source authorization, and provider copies** more deeply. Do not demand the same expensive battery of attack tests for every source-free fixture, yet never ignore real data because a file is named "synthetic".

### 33.4. Utility evaluation by use case

- Security: does it actually catch cross-tenant access, masking, and export bypasses?
- Migration: does it include old-schema edge values?
- UI: does it cover Unicode/empty/long texts?
- Performance: do distributions/latencies match the documented model?
- Analytics: are joins and groupings logical?
- AI: is evaluating a model on synthetic data only partial, not proving real-world performance?
- Retention: does it include active/expired/held/corrected cases?

**Passing privacy does not prove utility**, and passing utility does not prove privacy.

## 34. End-to-end test suite for Seed data minimization

| Scenario | Expected outcome |
| --- | --- |
| Unit test for a parser | No full DB required |
| Status contract test | Populate only fields needed for status |
| AuthZ test has one tenant | Reviewer requires adding a cross-tenant case |
| A/B share same local orderRef | API/SQL returns only the right tenant |
| Actor A reads order B | DENY |
| Revoked role re-reads resource | DENY |
| Bulk export from view-only role | DENY unless approved |
| Production clone proposed for local | DENY/review synthetic alternative |
| `sourceDataUsed=false` yet generator queries production | Finding and stop job |
| Fixture lacks owner/purpose | REJECT |
| YAML file states Synthetic/Public yet holds raw phone | Quarantine/review |
| Factory generates reachable phone number | No-live-contact guard and scanner |
| Email fixture targets external non-sandbox domain | Block outbound/test sink |
| Seed contains production API key | Secret scan fails |
| Default admin credential in test SQL | Policy fails |
| Seed profile enabled in production deploy | Deployment guard DENY |
| Test DB URL points to production host | Trusted DB identity preflight DENY |
| Test uses DBA credential | Least-privilege policy DENY |
| Fixture row budget exceeded | Reject or approved performance exception |
| Random generator reuses seed | Deterministic output within scope |
| Non-fixed clock causes flaky test | Use injected Clock/scenario time |
| Parallel jobs use same namespace | Detect collision/isolate |
| Seed re-runs with same PK | Proper idempotency semantics |
| `ON CONFLICT DO NOTHING` hides wrong values | Post-insert assertion fails |
| Cross-tenant FK shipment→order | DB constraint/test DENY |
| Negative fixture has invalid FK | Test expects rejection |
| Status DELIVERED before ASSIGNED | Workflow validation test fails |
| JSON payload has forbidden field | Serializer/schema test fails |
| ORM auto-loads CustomerEntity | Overfetch/field contract test fails |
| Emitted test event contains raw contact | Broker payload scan fails |
| Traces/logs print entire entity | Telemetry guardrail fails |
| Message key holds realistic fake email | Key/header minimization review fails |
| Test Kafka retry triggers duplicate SMS | No-live-side-effect + idempotency pass |
| DLQ retains raw exceptions long-term | Lifecycle/security finding |
| Browser screenshot shows real account | Block artifact/purge under policy |
| Visually redacted PDF retains text layer | File bytes/metadata test fails |
| OCR sample contains raw identity document | Quarantine |
| ZIP fixture contains traversal path | Safe extractor validation fails |
| Free text contains Unicode/long length | Validation test per expected outcome |
| Test fixture accidental SQL injection string | Parameter binding prevents execution |
| Data migration test needs old schema | Synthetic edge cases, no production dump |
| CI uses real customer snapshots | Exception approval/blocked by default |
| Source-derived sample keeps rare timestamp/linkage | Privacy review fails/transform |
| Model generator yields near-duplicate of source | Membership/linkage review before release |
| Test cleanup uses rollback only | External copies remain tracked |
| Test object file remains in bucket | Cleanup PARTIAL |
| CI artifact uploads raw DB dump | Artifact policy fails |
| Local test DB exists unowned | Inventory/expiry review |
| Hold on an exception source | Do not delete blindly; keep restricted |
| Restore old staging snapshot | Reapply current access/deletion policy |
| Materialized index retains data | Per-target disposal |
| Test account keeps cloud permissions post-teardown | IAM cleanup fails |
| Email/SMS mock configured with live endpoint | Egress test DENY |
| Test version adds sensitive field | Manifest/schema review required |
| QA fixture shared for public demo | Recipient-specific approval required |
| Perf dataset has many rows but is overly simple | Workload utility test fails |
| AI test prompt sends real doc to vendor | Block external egress without approval |
| Security audit uses sampled traces | Do not mark audit completeness VERIFIED |
| External provider only ACKs deletion | PENDING_EXTERNAL_VERIFICATION |
| Test report passed yet cleanup unverified | Overall PARTIAL |
| Reader lacks raw DB permission | Direct SELECT deny |
| Seed cleanup tries deleting another test's rows | Ownership check DENY |
| Production-like data in test credentials | Verify secret scope/environment |
| New module test when source classification changes | Trigger review/fixture updates |

### 34.1. Given–When–Then

~~~text
Given:
  - CI suite needs to test the order status endpoint
  - two synthetic tenants exist with orderRef=001
When:
  - test sends a request as tenant A actor
Then:
  - API returns only A's order and required status fields
  - querying B is denied
  - no real phone/address/customer notes needed

Given:
  - developer runs seed script twice
  - database only has synthetic data belonging to the suite
When:
  - second run completes
Then:
  - no unexpected duplicates created
  - expected values/constraints remain accurate
  - zero email/SMS/payment side effects

Given:
  - a CI worker accidentally points to the production DB
  - synthetic-test profile is enabled
When:
  - seed-loader prepares to write
Then:
  - DB identity/environment preflight DENY
  - zero production access/writes
  - log safe metadata finding, do not dump DB URL containing secret

Given:
  - a migration bug requires rare historical data
  - production sample lacks authorization
When:
  - fixture designer chooses test data
Then:
  - create synthetic edge case from bug shape
  - do not copy production record into repository
  - if synthetic is insufficient, open separate exception review

Given:
  - test rolled back database transaction
  - event and file still exist downstream
When:
  - cleanup workflow runs
Then:
  - broker/object/index/artifact targets are reconciled
  - overall is not VERIFIED while PENDING remains
~~~

### 34.2. Distinguishing privacy testing from source scanning

To prove a fixture emits no raw PII, require **no-source/lineage evidence, emitted bytes/logs checks, outbound guard tests, and accurate data categories**. A zero-match regex on field names is insufficient for free text or PDFs with hidden metadata.

## 35. Case study: Minimal seed for a Spring Boot logistics platform

### 35.1. Context

A system has these services:

~~~text
API Gateway
  -> Identity / Access Service
  -> Order Service
  -> Shipment Service
  -> Notification Service
  -> Document / OCR Service
  -> Reporting / Analytics
  -> Event Broker and Outbox
  -> Object Storage and Search Index

Environments:
  local developer
  CI ephemeral integration
  shared staging
  performance sandbox
  production (NOT for test seed)
~~~

The data model contains **customerRef, recipientName/phone, deliveryAddress, notes, shipment status, evidence PDFs, events, and access grants**. Multiple teams need seeds:

- QA: verify status lookups and tenant isolation.
- Developer: run local web UI with a few orders.
- Database engineer: verify FKs and schema migrations.
- Performance engineer: benchmark throughput on high volumes of fake orders.
- Security team: test role downgrades, masking, bulk exports, and deletions.
- Support: demo dispute resolution cases with fictitious PDFs.
- AI team: test OCR/document pipelines with fake documents.

### 35.2. Initial non-minimal state

A seed script reads a production dump of 150,000 orders, replaces names with "Test User" yet keeps **timestamps, zones, delivery notes, payment references, and evidence object links**. It uploads to the staging DB, indexes 150,000 search documents, emits events through a shared topic, and saves screenshots into CI artifacts. A notification test accidentally calls the SMS provider because preserved email/phone fields have valid formats.

Issues:

1. **Broad purpose:** simply testing status yet importing entire customer records.
2. **Unreviewed source:** production data was copied.
3. **Linkability:** timestamps/notes/links still trace back to real people.
4. **Excess copies:** DB, search, broker, object store, CI artifacts, and backups.
5. **Overprivileged service:** tests use credentials with production privileges.
6. **Live side effects:** notifications leave the sandbox.
7. **No lineage/retention:** unknown when and where to delete.
8. **False confidence:** file is named `fake-data.sql` so it is assumed "safe".

### 35.3. Plan to split seeds by use case

| Suite | Fixture set | Content limits | Verification |
| --- | --- | --- | --- |
| Local UI | 1 tenant, 5 synthetic orders | Fake status/zone/labels | No live provider calls |
| AuthZ integration | 2 tenants, 2 actors, 2 orders same `localRef` | No phone/address | Cross-tenant DENY |
| Shipment workflow | 1 order, 2 shipments, event versions | Only status/time/ref | Idempotency/state tests |
| Retention/deletion | 1 active, 1 expired, 1 hold | Synthetic `decisionRef` | Correct policy transitions |
| Database migration | V1/V2 schema, a few legacy edge rows | No production clone | Constraint/transform checks |
| Document/OCR | 2 fictitious PDFs/images | No real EXIF/contact/text layer | Byte/OCR scanner |
| Analytics | Aggregate-like synthetic relations | No raw personal data | Query/join correctness |
| Performance | Many rows generated from modeled distributions | No live identifiers | Throughput and load realism |
| AI evaluation | Fictitious docs/prompts/retrieval labels | No real customer chats | Evaluation+provider safety |

Do not force every test to use one giant "master seed". Use **reusable factory/schema assets**, yet each suite loads only its matching small graph.

### 35.4. Improved architecture

~~~mermaid
flowchart TD
    A[Test plan + fixture contract] --> B[Minimal synthetic generator]
    B --> C[Environment/credential preflight]
    C --> D[(Isolated test DB)]
    D --> E[Spring Boot test services]
    E --> F[(Test broker / outbox)]
    E --> G[(Test object store / search)]
    E --> H[Mail/SMS/payment mock]
    I[Classification + purpose policy] --> B
    I --> C
    J[Safe CI evidence collector] --> E
    K[Scoped teardown + verification] --> D
    K --> F
    K --> G
    K --> H
~~~

### 35.5. Implementation runbook

1. Build an **assertion-to-fixture matrix** across suites.
2. Separate approved reference migrations from demo/test seeds.
3. Write minimal factories with namespaces, fixed Clocks, and bounded counts.
4. Create **tenant A/B with colliding local IDs** to catch missing row scopes.
5. Create explicit valid/invalid FK, state, retry, and hold/deletion test cases.
6. Use test database identities and synthetic brokers/object stores.
7. Place production-secret/DB connection guardrails in pipelines and runtime.
8. Block outbound traffic to live contact/payment/vendor endpoints.
9. Test SQL constraints, API authorization, output projections, and logging.
10. Use completely fictitious generated PDFs/images, checking text layers and metadata.
11. Separate performance generators with row/byte/time budgets and owners.
12. When production-derived data is needed, require exceptions with source minimization.
13. Record manifests, generator/schema versions, purposes, labels, and retention.
14. Verify actual events/headers/logs and CI artifacts contain no raw source data.
15. After tests, clean up DB/broker/object/index/CI volumes per target.
16. Reconcile expired/held/corrected states and snapshot restore gates.
17. Do not mark overall `VERIFIED` while external providers or persistent backups remain unclear.
18. Review fixtures whenever schemas, classifications, purposes, or service owners change.

### 35.6. Illustrative acceptance results

~~~text
SOURCE_PROVENANCE:          VERIFIED (source-free generator)
TEST_DB_IDENTITY:           VERIFIED (CI sandbox only)
SCHEMA_AND_FK:              VERIFIED
CROSS_TENANT_AUTH:          VERIFIED
ROW_AND_FIELD_BUDGET:       VERIFIED
NO_LIVE_CONTACT:            VERIFIED
BROKER_AND_LOG_PAYLOADS:    VERIFIED
DOCUMENT_METADATA:          VERIFIED
DB_TEARDOWN:                VERIFIED
CI_SNAPSHOT_DISPOSAL:       PENDING
OBJECT_STORE_DERIVATIVES:   PARTIAL
OVERALL:                    PARTIAL
~~~

This is a **fictitious result** illustrating honest reporting. Tests passing does not mean every copy outside the DB is deleted.

### 35.7. Practice questions

1. Why does an integration test need only two tenants rather than 150,000 orders?
2. When is increasing seed count justified?
3. Why is replacing names/phones insufficient to sanitize a production dump?
4. Why are test mail sinks and egress denies more important than phone regexes?
5. Does a fixed random seed provide privacy guarantees?
6. What is the purpose of `testRunRef` and a fixture manifest?
7. Why does `ON CONFLICT DO NOTHING` require post-insert assertions?
8. Does transaction rollback delete emitted Kafka events and uploaded PDFs?
9. How do you test cross-tenant isolation when IDs collide?
10. Why can creating invalid fixtures in a shared database be dangerous?
11. When is a synthetic PDF with a fake text layer needed?
12. Why must a production migration script never automatically include demo customers?
13. Who is responsible for reviewing a production-derived exception?
14. When does a staging sandbox still carry high risk?
15. Which targets are commonly forgotten during test cleanup?
16. How should a "cleanup partial" result be reported?

## 36. Responding when real data is found in seeds or test environments

Suppose a `.sql`/`.json` fixture is found containing production phone/email values, or a CI screenshot shows a real customer. This is a **collection/sharing scope and access control incident**, not merely "swapping demo data".

### 36.1. Response process

1. **Confirm the finding** and classify: source, field, file/artifact, environment, sensitivity, timeframe.
2. **Halt further spread:** disable risky seed jobs, repo access, artifact exports, or test endpoints.
3. **Restrict access** to paths potentially containing raw data; do not publicize incident details prematurely.
4. **Preserve evidence under authority**, preferring safe metadata/`evidenceRef` over raw attachments.
5. Inventory copies: repository history, forks, CI logs, runner caches, DBs, backups, brokers, object stores, analytics, SaaS, vendors.
6. If real credentials/tokens were exposed, assess **rotate/revoke** and impact scope per process.
7. Distinguish **potential access** from **observed access/downloads** without fabricating events.
8. Select source-free replacement fixtures and fix the root cause.
9. Handle deletion/restriction per target, retention, and holds; do not blindly erase forensic evidence.
10. For external recipients, record **REQUESTED / ACK / APPLIED / VERIFIED** separately per evidence.
11. Run negative regression tests preventing production sources or raw logs from reappearing.
12. Close the incident with **verified scope, unknowns, and residual risk**, evaluating notification obligations under applicable policy/law.

### 36.2. Git history is not clean just by fixing HEAD

Deleting lines with real data in a new commit does not remove them from **history, clones, PR snapshots, CI caches, and artifacts**. Rewriting history or handling repository copies requires a plan aligned with ownership and dependencies; still evaluate access/rotation/incident scope, and never claim all copies are deleted merely because of a force-push.

### 36.3. Do not create additional copies while investigating

Putting raw SQL dumps in public tickets, pasting customer screenshots into chat, or sending files to online detectors expands recipients. Use **safe sample markers, content hashes, `sourceRef`, and restricted evidence storage** when needed; do not send raw data out of scope.

### 36.4. Conclusions must state clear limits

A DLP scan finding zero phone numbers after a fix **does not prove all snapshots, PDF metadata, free-text identities, or provider logs are clean**. Report verification **by target/method/coverage**, never making absolute promises.

## 37. Common mistakes

**Mistake 1 — "Dev/test is not personal data processing."** A production clone in staging still holds real data and out-of-purpose copies.

**Mistake 2 — "More seed data is better."** Excess data raises cost, noise, leak surface, and cleanup; aim for assertion coverage.

**Mistake 3 — "One tenant is enough to test authorization."** Fails to catch missing cross-tenant predicates when data is overly simple.

**Mistake 4 — "Random data surely won't collide with real people."** Generated emails/phones can belong to real individuals; block live outbound.

**Mistake 5 — "Seeding with Faker is automatically anonymous."** A library does not prove zero-source, block live contacts, or review model-trained outputs.

**Mistake 6 — "Swapping phone numbers is enough masking."** Addresses, notes, timestamps, OCR, and unique combinations remain linkable.

**Mistake 7 — "A fixed seed is a security control."** Determinism serves reproducibility, not privacy or credential protection.

**Mistake 8 — "Idempotent means zero side effects."** A DB upsert can still trigger events, emails, webhooks, or triggers.

**Mistake 9 — "Transaction rollback cleans up everything."** Kafka, object storage, logs, CI artifacts, and providers have separate lifecycles.

**Mistake 10 — "A synthetic-test profile blocks running in production."** If prod launches with the profile or broad credentials, the guard fails.

**Mistake 11 — "A script named local cannot run in production."** Runtime paths/configs must enforce boundaries.

**Mistake 12 — "Permission denied? Use DBA credentials."** Weakens least privilege instead of fixing isolation.

**Mistake 13 — "ON CONFLICT DO NOTHING is always right."** Can hide fixture drift, causing false-positive test passes.

**Mistake 14 — "Only the DB needs cleanup."** Test data can linger in DLQs/search/indexes/PDFs/backups.

**Mistake 15 — "Synthetic data is automatically Public."** Internal metadata, fake credentials, and model-learned outputs carry their own risks.

**Mistake 16 — "A PDF that looks blacked out is clean."** Text layers, EXIF, and embedded files can retain original content.

**Mistake 17 — "A production snapshot is the best golden fixture."** Real sources require permission, minimization, and lifecycle controls.

**Mistake 18 — "Keep seeds across every sprint just in case."** Retention needs owners/purposes and cleanup.

**Mistake 19 — "100% pass on security tests = all production permissions are safe."** Mocked coverage does not reflect every privileged/external path.

**Mistake 20 — "Deleting the file from Git ends the incident."** History, caches, tokens, and external copies still need reconciliation.

## 38. Pre-production/CI seed data minimization checklist

- **Purpose:** Every fixture has documented rationale and assertions.
- **Ownership:** Has a test owner/data owner when using non-synthetic sources.
- **Source necessity:** Prefer zero-production-source generation.
- **Classification:** Data categories/labels based on content, not filename.
- **Rows:** Row counts scoped per suite, avoiding full dumps.
- **Columns:** Only needed fields, no auto-copying entities.
- **Precision:** Time, location, and IDs at minimal sufficient granularity.
- **Relations:** Valid PK/FK, composite tenant scopes, and state transitions.
- **Negative tests:** Cross-tenant, revoked, bulk, malformed, invalid cases.
- **Synthetic identities:** `SYN` namespace, safe references, no real contacts.
- **Credentials:** No hardcoded production passwords/tokens/keys.
- **Outbound:** Mail/SMS/payment/webhooks use mocks/sandboxes.
- **Determinism:** Fixed Clock/seed per use case, never using seeds as secrets.
- **Idempotency:** Re-runs do not corrupt expected state.
- **Parallel isolation:** Per-job DB/schema/namespace per risk.
- **Migration separation:** Production reference data separated from demo/test seeds.
- **Runtime guard:** Block activation in production via deployment/DB IAM.
- **DB privileges:** No unnecessary admin connections.
- **Testcontainers:** Ephemeral volumes/logs/ports have cleanup.
- **Structured files:** PDF/image/OCR metadata/text layers reviewed.
- **AI:** Fake test prompts/docs; provider egress/purpose approved.
- **Events:** Do not emit full entities to shared topics, restrict headers/keys.
- **Logging:** Do not dump raw SQL binds/DTOs/requests/trace baggage.
- **DLP:** Supplementary scanners, not a substitute for source selection.
- **Production exception:** Requires owner approval, minimization, and privacy review.
- **Volume suites:** Performance workloads have dedicated budgets.
- **Cleanup:** Scoped DB deletes + broker/object/index/CI artifact disposal.
- **Retention:** Policy, expiry, owner, and backup/restore reconciliation.
- **Hold:** Do not blindly delete legally held evidence.
- **Review on change:** When schema/classification/recipient/consumer changes.
- **Verification:** Actual behavior/output, not only config/YAML.
- **Evidence:** Metadata-only, per-target PASS/PARTIAL/UNKNOWN.
- **No unsafe fallback:** Never open network/admin grants when tests fail.
- **Closure:** Do not mark verified while copies/providers remain pending.

## 39. Summary

**Seed data minimization** enables developing and testing on the **smallest dataset sufficient to prove behavior**, instead of creating unnecessary production copies. It is not merely lowering row counts: it also reduces **real data sources read, fields, precision, tenants/relationships, downstream copies, recipients, and retention periods**. A small fixture with thorough negative cases for authorization, FKs, retention, and malformed data is typically far more valuable than a giant production dump.

The workflow should be: **write assertions and data contracts → prefer synthetic/rule-based sources → build a bounded fixture graph → block live contacts/credentials and production DB access → generate deterministic, idempotent, isolated data → execute tests with accurate tenants/roles/schemas → control outbox/event/log/object/CI artifacts → clean up by ownership and retention → verify per target and document limitations**.

A seed suite is well-designed when it **covers the use case sufficiently, opens no new real-data leak paths, produces zero side effects outside the sandbox, is reproducible, and is disposed of across its lifecycle with evidence**. If any source, provider copy, backup, or artifact remains unverified, conclusions must remain **PENDING, PARTIAL, or UNKNOWN** instead of promising data is safe or deleted everywhere.
