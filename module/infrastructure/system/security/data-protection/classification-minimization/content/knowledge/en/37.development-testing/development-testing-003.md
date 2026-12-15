# Production copy prohibition

## Learning Objectives

After this lesson, learners can:

- Explain **Production copy prohibition**: by default, **prohibit copying real data from production to development, testing, QA, staging, sandbox, notebook, and unapproved external environments**, even when the data is labeled "sample", "backup", "masked", or "temporary".
- Distinguish between **production copying**, **controlled access to process a production purpose**, **synthetic data**, **anonymized data**, **pseudonymized data**, **masked copy**, and **simulating data using contracts/fixtures**.
- Identify the scope of **database rows/dumps, snapshots, CDC/messages, object/file stores, customer support tickets, logs/traces, attachments/OCR, BI exports, feature stores, embeddings, RAG, model/evaluation artifacts, backups, CI/CD artifacts, and local device caches**.
- Design **default deny, environment separation, least privilege, scoped access, network/egress controls, non-production account/project isolation**, and runtime policies for database cloning, restores, and data transfers.
- Select appropriate alternatives: **handcrafted fixtures, deterministic synthetic generators, property-based tests, contract testing, synthetic load/performance data, metadata-only diagnostics, and restricted production debugging**.
- Explain why **masking a few columns or hashing email does not automatically turn a database copy into anonymous data**, especially when join keys, free text, logs, identifiers, backups, and rare combinations remain.
- Establish an **exception workflow** for genuine technical needs that cannot be met by synthetic data: purpose, data owner, privacy/security review, reduced scope, recipient, location, expiry, access, monitoring, deletion, and evidence.
- Implement example **YAML policies, JSON Schema, SQL, Java/Spring Boot, Python synthetic generators, pipeline guardrails, and pseudo-IaC**; understand the limitations of illustrative configurations.
- Test **violations across multiple paths** such as refreshing QA from prod, restoring backups, debug exports, Kafka replay, support ticket downloads, vendor uploads, and unapproved model testing.
- Report **BLOCKED/APPROVED_EXCEPTION/EXPIRED/RECONCILING/VERIFIED/PENDING/UNKNOWN** statuses accurately within scope, without claiming all copies are deleted when unverified.

This lesson belongs to the **Development and testing** chapter in the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers designing data classification and minimization policies from inventory and sensitivity labels to purpose/sharing scope; applying masking, collection reduction, retention, deletion, and protecting logs, copies, and test data throughout the entire lifecycle. In this context, **Production copy prohibition** is an **organizational and technical guardrail**: the fact that dev/test environments are low-cost and data is "used for testing" **does not automatically expand the authority to process production data**. It is necessary to prevent **default copying**, design alternative paths with testing value, and, if an authorized exception arises, manage the copy as a sensitive asset with bounded scope and a provable lifecycle.

## 1. Definition of production copy prohibition

A **production copy** is any action that causes production data or representations linkable to production data to appear in a new resource, system, principal, environment, or recipient for development, testing, troubleshooting, performance testing, or experimentation.

It can be created by:

1. Dumping and restoring a database.
2. Snapshotting/cloning a managed database.
3. Running `SELECT *` and writing CSV/Parquet to storage.
4. Copying buckets or syncing objects.
5. Replaying production Kafka topics/CDC into a test broker.
6. Pulling production logs/traces onto a developer laptop.
7. Downloading support attachments to reproduce a bug.
8. Reading a few production rows and hard-coding them into a unit test.
9. Using real prompts or a real corpus as an AI evaluation dataset.
10. Copying feature stores, embeddings, or vector indexes.
11. Enabling full payload diagnostics and sending them to third-party monitoring.
12. Opening a staging namespace mounted to a production database read replica.
13. Restoring a production backup into a shared sandbox.
14. Taking a screenshot containing real records and attaching it to an issue/PR.
15. Syncing a production database to a personal machine via an IDE/plugin.

**Production copy prohibition** is a **deny by default** decision for these flows when entering an environment/recipient not approved to process that data category and purpose. It does not mean "prohibiting all production debugging"; debugging should use a **least-privilege production support workflow** and minimal data within the production boundary, rather than casually creating dev copies.

### A foundational policy

> **Without specific approval covering purpose, data, destination, duration, and controls, do not export or clone production data into development/testing environments.**

An exception, if permitted by organizational policy, must undergo prior review, have bounded scope, an expiration date, an owner, and a post-use disposal plan. **An "OK" message in chat does not by default replace a formal approval mechanism**.

## 2. Production, staging, QA, dev, and sandbox do not share the same trust boundary

| Environment | Common purpose | Recommended data policy |
| --- | --- | --- |
| Production | Serving real user operations | Real data under approved purpose, permissions, and retention |
| Restricted production diagnostics | Limited operational investigation | Minimal data only via approved mechanisms, audited |
| Staging/UAT | Pre-deployment integration testing | Synthetic/test dataset, do not accept prod copies by default |
| QA/integration | Regression and behavior checks | Deterministic synthetic fixtures |
| Developer local | Coding/experimental debugging | Synthetic/local fixtures, no raw prod |
| CI/CD runner | Automated build/test | Synthetic ephemeral datasets, no real secrets/PII |
| Performance/load test | Testing throughput/latency | Scoped synthetic volume/distributions |
| Analytics experiment | Testing SQL/features/models | Synthetic or real output processed under separate approval |
| External SaaS sandbox | Testing APIs/SDKs/vendors | Fake identities, keys, and files; approved external scope |
| Backup/DR controlled recovery | Operational recovery obligations | Dedicated recovery purpose, not for free-form dev testing |
| Test restored clone | Verifying restore | Requires authorized data, isolation, restore gate, and TTL |

Do not conclude that staging is "as safe as prod" merely because it is in the same cloud account, uses a VPN, or has encryption. **Environments differ in purpose, actors, log/backup policies, access controls, and recipients**; each must be analyzed specifically.

### Easily confused terminology

**"Pre-production" is not a label permitting raw production PII.** A staging environment using a production replica is a **new production data processing boundary** requiring corresponding review and protections, not an obvious exception.

## 3. Why does copying production data create risk?

Typical risks:

- Dev/test environments have broader permissions, shared credentials, or non-standard accounts.
- Debug logging is enabled, and request/SQL/error bodies record raw PII.
- Test duration is hard to define; data persists long after the ticket is closed.
- Copies spread across laptops, IDEs, chat, issues, PRs, and CI artifacts.
- Snapshots are placed into backups/replicas in other regions.
- Cloud storage uses misconfigured default public/cross-account sharing.
- Test data is written to external SaaS, AI model/evaluation APIs, or developer tools.
- Data has retention/hold obligations in prod that clones fail to update.
- A person who withdrew consent/updated information still has stale data in test.
- Real data gets mixed with synthetic data, losing track of source/processing basis.
- Tests send real emails/SMS/webhooks or create transactions toward real people.
- Security incidents in test may have less monitoring than in production.
- Deleting the test database does not delete logs, snapshots, objects, AI traces, or local exports.

### Relationship to data minimization

The question is not just "is it encrypted?". Ask:

1. Does the test case actually need **real contact information/people**?
2. Does it need **real records** or only schema/relationships/edge cases?
3. Does it need the **entire database** or just a few fake business states?
4. Why must data leave the system that holds its original purpose?
5. If data has been copied, can every derived copy be inventoried and handled?

**The most minimal data for testing is usually data that has never belonged to a real person.**

## 4. Scope of data requiring protection

"Production data" does not only consist of tables with an `email` column.

| Group | Examples | Risk when copied |
| --- | --- | --- |
| Direct identifiers | Email, phone, name, ID document | Direct identification and contact |
| Quasi-identifiers | Age, location, timestamp, occupation, rare combinations | Re-identification/linkage |
| Pseudonymous IDs | CustomerRef, device ID, account token | Can be linked back to the subject |
| Authentication data | Session cookie, API key, password hash | Credential compromise or misuse |
| Financial/health/sensitive | Transactions, health info, complaints | High personal impact |
| Support content | Notes, tickets, screenshots, attachments | Free text containing unstructured PII |
| Object storage | Images, PDFs, OCR, thumbnails | Raw files and derived copies |
| Events/CDC | Before/after row images, message headers | Record history and repeated PII |
| Logs/traces | URLs, headers, request body, SQL binds | PII/credentials outside the DB |
| Analytics/BI | Parquet, CSV, notebook outputs | Joins, small-cell leakage |
| AI/ML | Training/eval examples, feature vectors, RAG chunks | Linkability, memorization, inversion |
| Operations/backup | Database dump, snapshot, filesystem archive | Raw clones and data deleted in prod |
| Metadata | Paths, filenames, object keys, case/tenant refs | Can link to individuals |
| Configuration | Secrets, endpoints, tokens, service credentials | Access privileges to real systems |

**Prohibiting "production DB copy" is insufficient if object buckets, brokers, logs, screenshots, or model artifacts are still copied to dev/test**.

## 5. Original data, derived data, and "processed data"

A transformed copy can still be personal-related data:

- `SHA256(email)` can be guessed via dictionary attacks and linked across datasets.
- Replacing names/emails with fake values while keeping addresses, timestamps, and rare behaviors can still re-identify.
- A stable customerRef still points to a mapping table in another system.
- OCR has masked the ID number, but the image/filename/metadata remains unmasked.
- Embeddings still link to the source/subject or reveal features depending on the threat model.
- Model weights/checkpoints can memorize or leak training examples.
- Single-person group aggregates can allow content inference.
- A synthetic generator trained on raw data can reproduce rare samples.
- Logs are redacted after the collector, yet raw data still sits in the stdout buffer.
- An encrypted copy can still be decrypted by a principal in the test environment.

### Data state classification

| Type | Default for dev/test | What must be proven |
| --- | --- | --- |
| Real raw production | **Copy prohibited** | Only consider approved exceptions, if policy permits |
| Production pseudonymized | **Not considered safe by default** | Mapping/linkability, purpose, risk, recipients |
| Masked/scrubbed prod copy | **Not permitted by default** | Transformation scope, residual PII, copies, re-identification |
| Production aggregate | Review by sensitivity and output | Small groups, differencing, recipients |
| Irreversibly anonymized output | May be considered with appropriate verification | Threat model, releases, lawful/policy review |
| Synthetic from rules/fixtures | Preferred | Not mixed with raw, valid source and license/contract |
| Synthetic trained on production | Requires privacy evaluation | Memorization, similarity, membership risk |
| Fake secrets/credentials | Preferred | No access to production services |
| Prod diagnosis metadata-only | Subject to permissions in prod system | Purpose, actor, reason, query boundaries, audit |

**Self-assigned labels like "masked", "anonymized", "tokenized", or "synthetic" on a file are not sufficient evidence to grant copy permissions**.

## 6. Threat model: who can create a copy?

Do not look only at data engineers. Different actors have copy paths:

1. Developer running a query in a SQL IDE.
2. QA clicking "refresh staging from production".
3. SRE restoring a snapshot into a test account.
4. Support attaching a screenshot/raw attachment to a bug tracker.
5. CI runner using a production connection string.
6. ORM migration/test setup accidentally pointing at the prod database.
7. Feature team exporting a training sample into a notebook.
8. LLM evaluation tool loading real customer dialogs.
9. Observability agent sending raw request spans to a sandbox.
10. Data integration SaaS syncing an entire table to a dev workspace.
11. Broker admin replaying a production topic into a test broker.
12. Vendor support engineer taking a dump for diagnostics.
13. Designer/product analyst downloading a CSV and putting it into a shared spreadsheet.
14. An "environment clone" automation copying logs/secrets/caches as well.
15. Test user uploading real photos/documents into a test system.

### Trust boundaries

```mermaid
flowchart TD
  PROD["Production assets: DB/object/log/event/AI"] --> E{"Cross-boundary copy request"}
  E --> DEC["Policy decision: class + purpose + recipient"]
  DEC --> G{"Approved purpose, data scope, destination?"}
  G -- "No / unknown" --> BLOCK["BLOCK + metadata-only audit"]
  G -- "Yes, exceptional" --> R["Restricted review and controls"]
  R --> TRAN["Minimal approved transformation/transfer"]
  TRAN --> ISO["Isolated recipient with TTL and no egress"]
  ISO --> VER["Per-target inventory and verification"]
  FIX["Synthetic/contract fixtures"] --> DEV["Dev/QA/CI/performance tests"]
  BLOCK --> DEV
  DEV --> CHK["Testing outcome without production PII"]
```

The diagram illustrates **a default-deny posture** and an authorized exception flow, not a recommendation to "allow copying" once a tool encrypts it. **Data flowing back** from test into production or external vendors due to misconfiguration must also be considered.

## 7. Which specific operations should be denied by default?

Actions worthy of deny rules:

- `pg_dump`/database export from production to an unmanaged test destination.
- Creating/restoring a prod snapshot into an unapproved dev/subscription.
- `CREATE TABLE AS SELECT` in a dev warehouse reading through a prod connector.
- Batch ETL replicating full source rows from prod to non-prod.
- Cloud object `sync/cp` from restricted source buckets to a sandbox.
- Copying live customer tickets, identity photos, voice/audio, or chat content into fixtures.
- Replaying production events/CDC into test topics or local Kafka.
- Collecting logs from prod into an unapproved non-prod dashboard.
- CI tests reading prod using real credentials or reused env vars.
- Sending raw production samples to an unapproved AI sandbox/provider.
- Exporting a raw dataset to a developer machine, shared drive, or issue attachment.
- Debug endpoints returning full database entities or heap dumps.
- Test restores placing prod backups into environments with broad access.
- Using production secrets/keys/tokens for integration testing.

### A "small copy" is still a copy

A `SELECT * LIMIT 10` is not inherently safe. Ten rows can contain identity documents, secrets, or sensitive notes; even **a single row** can violate purpose and sharing restrictions.

### Do not prohibit what is necessary to operate prod

A runbook investigating a case may access real records **right inside the production boundary** under need-to-know and time limits; that does not mean downloading locally is allowed. When evidence is needed, use **scoped metadata or a restricted evidence store** under authorization.

## 8. Environment isolation: layers that must be separated

| Layer | Production | What non-production needs |
| --- | --- | --- |
| Cloud account/project/subscription | Where real data is processed | Separate resources/guardrails where possible |
| Identity/roles | Prod principals | Dev roles cannot read raw prod by default |
| Database credentials | Production scope | Test credentials have no prod permissions |
| Network/peering | Controlled egress | Block routes to prod DB/object/broker except approved workflows |
| Secret store/KMS | Prod keys/secrets | Fake/isolated keys, do not copy decrypt grants |
| Object storage | Prod buckets | Separate fake buckets, prevent out-of-scope sync/replication |
| Message broker | Prod topics/subscriptions | Separate test topics/ACLs, synthetic payloads |
| Logs/APM | Prod telemetry | No cross-environment raw export |
| SaaS integrations | Prod tenants/recipients | Sandbox accounts do not receive real data |
| Email/SMS/payments | Real endpoints | Sinks/mocks, do not send to real people |
| Backups | DR/recovery policy | Test data does not originate from prod snapshots by default |
| CI/CD | Prod deploy pipeline with auth checks | Test jobs do not inherit prod secrets |
| Feature/model tooling | Prod features/training | Synthetic data and isolated model experiments |
| Developer devices | Restricted remote sessions if approved | Do not retain raw dumps/local copies |

**Separating accounts is insufficient if a cross-account service account has copy permissions**. Trust policies, resource grants, IAM inheritance, VPC endpoints, proxy routes, and external SaaS connectors must all be checked.

## 9. Default-deny on the export path, not just at the destination

An organization might try to verify "dev DB contains no raw PII" via a weekly scanner. It is better to block **export paths from prod**:

1. Prod backup/export permissions restricted to dedicated reviewed roles.
2. Dev identities lack `SELECT/EXPORT` on prod.
3. Prod resource policies disallow arbitrary cross-account copies.
4. Network boundaries block dev to prod database/API, except approved paths.
5. CI/test secrets contain no production credentials.
6. Gateway/data transfer service enforces declaration of destination/purpose.
7. DLP/egress monitoring detects anomalies such as dumps, CSVs, archives, schema-rich payloads.
8. Object/version/copy inventory clearly tracks source and recipient.
9. Audit every export/restore request without logging raw bodies.
10. Policy drift detection when IAM or network changes occur.

### Defense in depth

Destination-side DLP scans help detect violations but **cannot replace blocking at the source**: data has already left prod before the detector alerts. A single blocking layer can fail due to misconfiguration, so multiple layers are needed without conflating each layer's responsibility.

## 10. Synthetic fixtures: the default choice

A **synthetic fixture** is data created by test authors or generators with fake values to test functionality without needing real people.

Example:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "SUBJECT-TEST-104",
  "caseRef": "CASE-TEST-104",
  "contactEmail": "test.user@example.test",
  "fakePhone": "000-000-0123",
  "status": "VERIFICATION_PENDING",
  "reasonCode": "DOC_REVIEW",
  "fakeIdentityNumber": "SYNTHETIC-ID-104"
}
```

The `example.test` domain is reserved for examples/testing and is not linked to real people. `000-000-0123` is only a placeholder and **must not be used to send real SMS**; when testing phone validators, choose test numbers permitted by the provider/plan or use a mock sink.

### What makes a good fixture?

- Repeatable, not changing arbitrarily with time.
- Covers realistic logic states and edge cases without copying real content.
- Easy to identify source and purpose.
- Contains no secrets, access tokens, or active customer references.
- Includes multi-tenant/cross-role negative cases.
- Supports schema versions and migrations.
- Does not send notifications/webhooks to real recipients.
- Has cleanup/TTL if creating objects in shared test infrastructure.
- Uses only clearly fake identities/documents.
- Has validation to detect real-looking PII or real domains accidentally introduced.

## 11. Deterministic synthetic generation and property-based testing

Handcrafted fixtures suit small unit tests; to test many states, a generator with a **fixed seed** can be used.

```python
from dataclasses import dataclass
from random import Random

@dataclass(frozen=True)
class FakeCase:
    tenant_ref: str
    case_ref: str
    email: str
    status: str
    duration_ms: int

def generate_fake_cases(seed: int, count: int) -> list[FakeCase]:
    rng = Random(seed)
    states = ("PENDING", "VERIFIED", "FAILED")
    items: list[FakeCase] = []
    for index in range(count):
        items.append(FakeCase(
            tenant_ref=f"TENANT-TEST-{index % 3}",
            case_ref=f"CASE-TEST-{index:06d}",
            email=f"fake-{index}@example.test",
            status=states[rng.randrange(len(states))],
            duration_ms=rng.randrange(100, 5000)
        ))
    return items

a = generate_fake_cases(seed=2026, count=100)
b = generate_fake_cases(seed=2026, count=100)
assert a == b
assert len({x.case_ref for x in a}) == 100
assert all(x.email.endswith("@example.test") for x in a)
```

**This is a simple generator for learning purposes**. It does not guarantee realistic distributions, referential integrity across all tables, schema complexity, or special transaction states.

### Extending for effective testing

- Randomized testing with reproducible seeds and shrinking on failure.
- Factories for business aggregates, not just random strings.
- Constraints: unique keys, foreign keys, tenant boundaries.
- Boundary values: empty, overly long, null, Unicode, invalid format.
- State transitions: pending→verified→expired/revoked.
- Multiple versions/CDC replay, out-of-order events.
- Error-path mocks: timeout, partial failure, duplicate delivery.
- Graph/RAG/object relationships per fake test scenario.
- Safe email/SMS/webhook sinks.
- Verify the generator does not read production sources or real profiles.

## 12. Contract tests instead of database copies

Many teams want to clone production out of fear that synthetic data "is not realistic enough", yet bugs often belong to **contracts/schemas**.

Instead of copying the prod DB, test:

- API OpenAPI/JSON Schema compatibility.
- Protobuf/Avro backward-forward compatibility.
- Database migrations on schema + synthetic records.
- Referential integrity, enum/state mapping.
- Service-to-service contract tests.
- Consumer-driven contracts.
- Event payload allowlists and unknown-field handling.
- Serialization/deserialization across versions.
- Latency/capacity with synthetic volumes.
- SQL query plans with generated data distributions when appropriate.
- Error codes, retries, idempotency, transaction isolation.

### Example

```text
Problem: Staging fails because of a new verification_status enum.
Risky shortcut: Copy prod database to staging.
Safer alternative:
  1. Use an authorized schema version/migration diff.
  2. Create old/new enum fixtures using synthetic cases.
  3. Test reader/writer compatibility.
  4. Test unknown enum states and rollback.
  5. Monitor production errors via metadata count/code, not raw rows.
```

A **schema-only export** may be lower risk than a data dump, but it still must be reviewed because schema names, comments, defaults, grants, sample values, or migration scripts can contain PII, secrets, and sensitive topology.

## 13. Anonymization differs from masking and pseudonymization

| Technique | Nature | Can be used as default for dev/test? |
| --- | --- | --- |
| Handcrafted fixtures | Fake data not learned from raw | **Preferred**, if genuinely fake |
| Deterministic synthetic rules | Fake data generated from schema/rules | **Preferred**, if not pulling raw |
| Synthetic model trained on prod | Data generated from a model trained on raw | **Not by default**, review memorization |
| Column masking | Partially obscures a field | **Not by default**, raw/quasi-IDs still present |
| Redaction | Replaces sensitive fields/text with placeholders | **Not by default**, other fields/copies remain |
| Hash/SHA-256 | Digest, vulnerable to linking/dictionary guessing | **Not anonymization** |
| Tokenization | Replaces ID with a mapped token | **Pseudonymization**, still linkable |
| Generalization/bucketing | Reduces precision | **Insufficient alone** |
| Suppression/aggregation | Hides rows/groups or produces counts | Requires small-group/differencing review |
| Formal privacy mechanisms | Guarantees per threat model and application method | Only within the evaluated scope |
| Approved irreversible anonymization | No longer practically identifiable in the reviewed context | May be considered, requires evidence/approval |

**A tool named `anonymize-prod.sh` does not prove the output is anonymous.** Fields, joins, mapping keys, free text, metadata, old copies, and recipients must all be evaluated. No single name/email replacement technique automatically guarantees non-re-identification in every situation.

## 14. Re-identification risk in a "masked production copy"

Example of a customer table:

| customer_ref | email | birth_year | district | appointment_time |
| --- | --- | --- | --- | --- |
| r-001 | fake@example.test | 1987 | ZONE-7 | 2026-11-20 08:41 |

Even though the email is fake, the combination of **birth year + district + exact timestamp + stable customer_ref** can link to external records or logs. If support notes remain, they may contain real names/IDs in free text.

### Places masking misses

1. Nested JSON/JSONB and arrays.
2. Free-text tickets/notes/search queries.
3. Images/PDF/OCR/audio/video.
4. File names/object keys and metadata.
5. SQL bind logs, HTTP traces, and error bodies.
6. Stable external IDs in joins.
7. History/audit tables and temporal versions.
8. Read replicas, snapshots, and WAL/CDC.
9. RAG chunks, embeddings, feature stores.
10. BI exports, notebooks, and plot labels.
11. Secrets/session tokens/private keys.
12. Existing test backups remaining after "cleaning" main tables.

### Principle

If data has a production origin and remains linkable, **treat it as a sensitive asset** until an authorized control/assessment confirms the appropriate scope. Do not use "email has been masked" as permission to copy freely.

## 15. Production data subset: smaller does not mean appropriate

A common request: "Just give me 100 real rows to reproduce the bug." This is still **production-derived data**.

Questions to ask:

- Can the bug be reproduced with a fixture containing only state/schema?
- If not, what **property/shape/pattern** is needed instead of raw content?
- Can the data be turned into counts, histograms, or enum distributions?
- Can production be checked using an authorized metadata-only query?
- Can restricted remote debugging without download be used?
- If a sample is needed, who grants authority and what are the sensitivity/retention terms?
- Do copies exist in tickets, laptops, CSVs, IDEs, or staging logs?

A dataset taking 1% from production can still contain **100% of prohibited data categories**. Sampling reduces volume but does not automatically lower sensitivity level or expand purpose scope.

## 16. Do not use production secrets in non-production

Copied data can drag secrets along:

- Database URL/password.
- JWT signing/private keys.
- OAuth refresh tokens, API keys.
- Session cookies.
- Webhook secrets and email provider credentials.
- KMS grants/backup key material.
- Payment gateway live credentials.
- Access tokens in logs/request headers.
- Still-valid object signed URLs.
- CI/CD deployment credentials.

### Principles

1. Tests use **sandbox credentials** without prod access.
2. Do not commit secrets to repositories or fixtures.
3. Dev/test secret stores are separated from prod.
4. Production environment variables must not be inherited by test workers.
5. Config/DB snapshots must strip sensitive credentials and connection details before any approved reuse.
6. Outbound email/SMS/payment/webhooks must route to mock/sandbox sinks.
7. If a secret leaks into test, perform appropriate **incident response and rotate/revoke**; simply deleting the file is insufficient.
8. Check SDK/client debug logs that might record tokens.
9. Restrict permissions of principals creating/copying backups.
10. Maintain policy drift tests for credentials, networks, and destinations.

**A production credential is not "test data"; it is access to a real system**. A clone connected to real services can cause impact outside the development boundary.

## 17. Database clone/snapshot/restore: points to control

DB services may support logical dumps, physical snapshots, clone/COW, and point-in-time restore. Mechanisms vary, yet every method can create **a copy of production data**.

| Method | Specific risks |
| --- | --- |
| `pg_dump`/`mysqldump` | File contains rows, schema, comments, grants, sensitive data |
| Managed DB snapshot restore | Clones entire DB/roles/settings, replication, and backups |
| Copy-on-write clone | Appears to "copy zero bytes" yet still serves real data via shared blocks |
| Read replica connected from staging | Creates no dump file but opens read access outside purpose |
| Logical replication/CDC | Continuously streams raw data into non-prod |
| Backup archive extraction | Versions/history or data already deleted in primary |
| Table export / CSV | Hard to manage identity/retention/offline distribution |
| Query/BI federated connection | Indirect reads and materialized query caches |

### Critical guardrails

- Non-prod roles **must not** create/restore prod snapshots by default.
- Restore destinations must check account/project, region, IAM, secrets, egress, naming, and tags/policies.
- Backup controls must distinguish **approved DR testing** from dev dataset refreshes.
- Do not start public/API serving or background jobs before the **restore reconciliation gate**.
- Block or mock outbound services so real emails/charges/payments are not sent.
- If an approved exception exists, apply restrictions **before** non-prod users gain read access.
- Inventory old versions/snapshots, log/backup copies after restore.
- Clean up test resources/volumes by TTL; do not rely solely on deleting a deployment.
- Verify masked transforms execute inside the right isolated boundary with least privilege, rather than copying raw to dev and masking later.
- Record per-target completion and limits; do not claim physical wipe from an API "success".

## 18. Object storage and file attachments in test environments

A DB clone may hold only references to production object storage. Conversely, an object bucket copy may carry sensitive data that the test database is unaware of.

### Copy paths

- `cloud storage sync` of an entire document image bucket.
- `rsync` of support attachments to local machines.
- OCR job copying raw PDFs into a processing bucket.
- Thumbnails/previews still containing people's images.
- Object keys containing emails/identity numbers.
- Document text chunks ingested into a test RAG/vector index.
- Old object versions/generations still containing raw data masked in current.
- CDN/preview cache retaining images after the source is deleted.
- Uncleaned multipart/temporary uploads.
- External AI/OCR providers keeping request logs/backups.

### Policy

Use **fake documents/watermarked synthetic images per test purpose**, with object refs not belonging to prod; test public/private/tenant isolation with synthetic canaries. If real file-format behavior must be tested, use **valid team-created fixtures** or licensed datasets meeting the purpose, avoiding downloading real identity documents to dev.

**A reference to a production object is still a production access path**; do not treat "copying only the ID, not the file" as safe if the dev service still holds credentials to read the real object.

## 19. Message brokers, CDC, and event replay are also production copies

A common behavior:

```text
Production topic: customer.events
  -> "replay to staging for debugging"
  -> staging topic: customer.events.test
  -> retry/DLQ
  -> consumer logs
  -> analytics/test exports
```

Even without a database dump, **message payloads can contain PII, before/after row images, tokens, linkable IDs, and personal metadata**. Broker retention and replication can keep data alive long after the debug job finishes.

### What to check

- Producer source environment is authenticated, not judged solely by topic name.
- Payload classification/data categories and allowed recipients.
- Topic ACLs, consumer groups, cross-cluster replication.
- CDC snapshots, backfills, incremental streams.
- Whether payload includes before-image/full row or only approved event fields.
- Whether the partition key contains email/phone/stable personal ID.
- Whether replay includes source revision/tombstone and deletion ledger checks.
- Retries, DLQ, event backups, spools, and connector logs.
- Retention/egress terms of the broker SaaS/subprocessor.
- Whether synthetic test messages preserve required referential integrity, timestamps, and ordering.

### Safe alternative

Use **generated test events** with matching schema, version, state transitions, and fault cases. If exact schema compliance of a production stream must be checked, use **contract/schema metadata** and compatibility tests instead of replaying raw event bodies.

### Replay after deletion

If a record has been deleted or a subject requested processing restriction, **replaying old events into a test environment** can resurrect data in indexes or DBs. For any authorized replay, current source revision/tombstone logic and recipient/retention reviews are required; never treat an archive as exempt from current policy.

## 20. Logging, telemetry, and error artifacts are silent copy paths

Dev/test environments often enable `DEBUG`, HTTP wiretap, SQL bind logging, APM payload capture, and crash diagnostics. This makes a prod dataset copy even more dangerous:

- HTTP request/response bodies are logged.
- Full URLs/queries contain email addresses or bearer tokens.
- SQL bind parameters contain PII.
- Exception messages contain rejected raw rows.
- Object filenames/path metadata contain real names.
- Tracing baggage/MDC contains user identifiers.
- AI prompts, tool arguments, and retrieved docs are logged.
- Stack dumps/heap dumps retain data in memory.
- Test failure screenshots/videos contain real personal information.
- CI artifacts attach full inputs/outputs.
- Error tracking SaaS receives raw payloads.
- Log search indexes have separate retention and ACLs.

### "Only log status" tests are not enough

Even when a developer fixes the app logger, reverse proxies, OpenTelemetry SDKs, collectors, error trackers, and CI runners may capture bodies automatically. **Not logging at the source is the primary defense; collector redaction is only a supplementary layer**.

### Desired evidence

```json
{
  "eventType": "test_access_denied",
  "requestRef": "REQ-TEST-104",
  "principalRef": "ACTOR-TEST-07",
  "sourceEnvironment": "PRODUCTION",
  "destinationEnvironment": "DEVELOPMENT",
  "operation": "SNAPSHOT_EXPORT",
  "reasonCode": "PRODUCTION_COPY_PROHIBITED",
  "decision": "DENY"
}
```

This is fake metadata. Do not include full object URIs, SQL bodies, raw rows, exception payloads, or secrets in audit logs.

## 21. Analytics, BI, and ML datasets: copies are not necessarily named "prod"

A notebook can run SQL against a production warehouse and write:

```text
~/Downloads/customer_sample.parquet
experiments/train_cases_v3.csv
model-evaluation/errors.json
test_embeddings/vector-index/
notebook-checkpoint.ipynb
```

Those files may contain direct/indirect identifiers, inferred sensitive scores, free text, and subject mappings. **Renaming a dataset does not change its source or usage rights**.

### Common export paths

1. Analyst downloads Parquet/CSV from the warehouse.
2. Jupyter checkpoint saves a dataframe preview.
3. Model training job saves example inputs/predictions.
4. Embedding pipeline ingests raw text into a vector index.
5. RAG evaluation retains prompts, retrieved passages, and answers.
6. Labeling vendor receives customer tickets.
7. Model registry uploads an artifact with evaluation samples.
8. Debug dashboard contains errors with user identifiers.
9. Feature store offline dump used for load testing.
10. Shared drive holds chart/plot hover metadata.

### Recommendations

Use synthetic datasets with statistical shapes/constraints suitable for the test; for real model risk, perform evaluation inside an **approved secure processing boundary** and export only authorized aggregate/metric metadata. When testing AI, use **synthetic prompts/documents and mock tool outputs**, and test prompt injection/cross-tenant isolation using fixtures without real people.

### Synthetic data generated from production also needs review

If a generator/model is trained on production data, evaluate training purpose, usage rights, memorization/membership inference, rare data, similarity tests, and retention of the generator/training artifacts. Do not slap a `synthetic` label on it and drop all controls.

## 22. Developer laptops, desktops, and shared workspaces

A personal machine typically has:

- Browser cache/history/downloads.
- IDE local history and database connection metadata.
- Shell history; process command lines with secrets.
- Local Docker volumes/databases.
- System crash/hibernate/page files.
- Cloud sync folders, backup agents.
- Screenshot/clipboard managers.
- Git history, patches, snippets.
- Notebook autosaves.
- AI coding assistants/project indexing.
- Debug/telemetry plugins.
- File sharing and messaging clients.

### Do not justify via "only kept locally"

A disk-encrypted laptop still carries risks of stolen credentials, cloud sync, extension access, backups, and users lacking need-to-know. **Developer local is not an environment authorized to process production data by default**.

### Operational alternatives

- Synthetic local datasets and mock services.
- Authorized read-only production diagnostic dashboards with aggregates/metadata.
- Controlled restricted remote access/jump environment, disallowing downloads/clipboard copying where appropriate.
- Approved production incident workflow with minimal session logging.
- Reproducible fixtures built from bug patterns, not copied values.
- Release only masked/aggregate evidence after approval under the threat model.

Even "just a screenshot" can contain names, emails, or account numbers. Bug trackers often have different access and retention than production; minimize by using mock reproductions.

## 23. CI/CD pipelines and test runners

CI typically clones repos automatically, downloads dependencies, runs tests, and uploads artifacts and logs to broadly shared systems.

### Controls

1. Do not grant production database dump/read credentials to standard CI jobs.
2. Separate deployment credentials from test credentials.
3. Do not use prod secrets in fork/pull request builds.
4. Integration tests use testcontainers/mocks/synthetic test DBs where appropriate.
5. Build logs must not print environment variables, request bodies, or raw fixtures.
6. Do not upload database dumps, heap dumps, or screenshots containing real data.
7. Test result artifacts have defined TTL, access, and storage locations.
8. Prohibit pipeline actions from executing prod→test snapshot exports without a privileged approval path.
9. Review SaaS CI providers/hosted runners under recipient contracts.
10. When a pipeline job reads approved production diagnostics, restrict to metadata/aggregates and check owner/duration.
11. Segment networks so CI cannot connect to the prod DB arbitrarily.
12. Use canary tests to verify policy when new roles are granted.
13. Check whether pipeline caching/docker layers store unintended data.
14. Review rebuild/rollback steps to ensure they do not restore production data.

### Anti-pattern

```yaml
# Do not do: example describing prohibited behavior, not for execution.
ci_test_job:
  test_data_source: live_production_database
  environment: developer_test
  before_script:
    - "export_all_production_rows"
  artifacts:
    - "production_dump.sql"
```

Such jobs create both a production copy and a CI artifact containing PII. Generate fixtures inside the pipeline and **ensure there is no path to the production database**.

## 24. Testing external/third-party SaaS environments

Easily forgotten services:

- Email/SMS sandboxes.
- Payment gateway sandboxes.
- CRM/support ticket demo tenants.
- Crash-reporting/observability SaaS.
- Browser testing services/video recorders.
- AI model, OCR, and annotation sandboxes.
- Data quality/fraud detection trials.
- Feature flag/analytics workspaces.
- File converter/document preview providers.
- API testing collections with saved examples.

### Default data

- Fake accounts, names, company references.
- Testing-only `example.test` emails.
- Provider-designated test numbers/tokens/card values or mock endpoints, never real numbers.
- Synthetically generated or licensed documents.
- Test-only API keys without production privileges.
- Field-minimized events/query payloads.
- Approved recipient list with expiry.
- Clean up test data after the workflow completes.

"The partner also has ISO certification" **does not replace deciding whether production PII may be sent for testing**. Contracts, purpose, retention, subprocessors, and destination still require review.

## 25. Performance/load testing without a real database

A common reason to copy prod is wanting to preserve realistic **data volume, skew, selectivity, distributions, and query performance**.

### Approaches

- Generate millions of synthetic records matching schemas, indexes, and constraints.
- Simulate distributions using parameters that do not expose raw person-level data.
- Create synthetic hot/cold partitions, long tails, and sparse keys.
- Use event generators for message throughput and out-of-order retries.
- Create fake binary files by size/type without containing real documents.
- Benchmark with generated text lengths and index cardinalities.
- Check p95/p99, DB query plans, lock contention, and cache hit rates.
- Separate testing of **throughput** from testing of **statistical prediction quality**.
- Use permitted production aggregate metrics (e.g., counts/histograms) to calibrate workloads if reviewed.
- Do not log raw query parameters or backfill production into load tests.
- Check rate limits so load tests do not accidentally call live email/payment/AI endpoints.

### What synthetic data does not simulate perfectly

- Complex behavioral correlations.
- Specific long-tail distributions.
- Historical dirty data.
- Rare outliers and anomalies.
- Specific optimizer statistics.
- Business constraints not encoded by the generator.

Those are **limitations to document and improve in the generator**, not automatic authorization to clone prod. Safe aggregate metrics, histograms, synthetic edge cases, or restricted production diagnostics can supplement this.

## 26. When reproducing a bug that only occurs on real data

Bugs sometimes depend on:

- Unicode normalization.
- Null/empty semantics.
- Unusual encodings.
- Schema field drift.
- Old enum values.
- Broken foreign-key relationships.
- Time zones/daylight saving boundaries.
- Timestamp precision.
- Numeric overflow.
- Nested JSON/free text.
- Object metadata/versioning.
- Message order/concurrency.
- Rare state combinations.

### Process before considering an exception

1. Collect **error codes, schema/field paths, row counts, shapes, and versions**, not raw values.
2. Isolate the minimal failing input using **equivalent fake values**.
3. Record the state machine and failing transition.
4. If needed, run **restricted read-only production diagnosis** by authorized personnel, without exporting.
5. Use fake data to reproduce the logic in unit/integration tests.
6. Check production-safe query plans and telemetry metadata without PII.
7. If still insufficient, the data owner and privacy/security review **a limited exception**; do not rely on a developer deciding unilaterally.
8. If the exception cannot be made safe, keep investigation inside the production boundary and find another approach.

### Example

A bug occurs when a user name exceeds 200 Unicode code points with combining marks. There is no need to copy a real name; generating fake `"a" + combining marks` suffices to trigger the bug. **The test subject is the formatting property**, not a person's identity.

## 27. Exception policy: exceptions are a narrow path, not the default path

An organization may have very limited cases needing production-derived data to verify a phenomenon irreproducible with synthetic data. When **policy and applicable obligations** allow, a minimal exception workflow requires:

- A specific reason in the request, not just "debug".
- Proof that synthetic/contract/metadata-only alternatives were tried.
- Enumeration of required **field/row/time scope** and data categories.
- Processing basis/purpose review with the data owner and privacy/legal as needed.
- Security risk assessment and classification of the output.
- Recipient, account/project, region, and processor approvals.
- Limits on actor/role, session, network, download, and clipboard/egress.
- Transformation **before transfer** at a secure boundary where appropriate.
- Ensuring no raw secrets/credentials are sent.
- Automatic expiry, retention/hold constraints.
- Lineage/copy inventory including logs/backups/processors.
- Per-target cleanup/verification and owner.
- Audit metadata for decision/execution/evidence.
- Revocation/incident process if out-of-scope activity is detected.

### Do not use exceptions to subvert the principle

If the purpose can be solved with synthetic/contract tests, **do not grant an exception just because copying is easier**. Exceptions may require high-level approval and remain **disallowed** if data or contracts prohibit dev/test use.

### Signs of an unsubstantiated exception request

```text
"Give me the entire prod DB for two weeks to test"
"Copy 5 million user rows, but email is masked"
"Dump it and put it on the shared drive, I'll delete it after testing"
"Send raw logs to AI so the model can look at the bug"
"Restore the production backup to staging, everyone uses it"
```

All examples above must be denied under default policy and redesigned in scope.

## 28. Explicit state-based exception workflow

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> ALTERNATIVE_REVIEW
  ALTERNATIVE_REVIEW --> DENIED: Synthetic/contract sufficient
  ALTERNATIVE_REVIEW --> PRIVACY_SECURITY_REVIEW: Genuine limited need
  PRIVACY_SECURITY_REVIEW --> DENIED: Policy/basis/controls insufficient
  PRIVACY_SECURITY_REVIEW --> APPROVED_SCOPE: Authorized exceptional use
  APPROVED_SCOPE --> ISOLATED_TRANSFER
  ISOLATED_TRANSFER --> RESTRICTED_USE
  RESTRICTED_USE --> EXPIRED
  RESTRICTED_USE --> REVOKED: Scope violation or incident
  EXPIRED --> CLEANUP_RECONCILIATION
  REVOKED --> CLEANUP_RECONCILIATION
  CLEANUP_RECONCILIATION --> VERIFIED_WITH_SCOPE: Targets addressed
  CLEANUP_RECONCILIATION --> PENDING_RETRY: Some copies unresolved
  PENDING_RETRY --> CLEANUP_RECONCILIATION
  DENIED --> [*]
  VERIFIED_WITH_SCOPE --> [*]
```

### Why does `APPROVED` not yet mean copying is allowed?

Approval is only a **conditional decision**, typically requiring environment controls/transformations prior to transfer. If the recipient is incorrect, role grants are not narrowed, retention expires, or source classification changes, **approval must be re-evaluated**.

### Why does `EXPIRED` not yet mean deleted?

Reaching the end of allowed usage time should only **block access and initiate cleanup**; copies/replicas/logs/backups/processors must be verified. Do not report `VERIFIED_DELETE` merely because a TTL field expired.

## 29. Minimum controls checklist for exceptions

| Control | Requirement and rationale |
| --- | --- |
| Purpose binding | A specific test/incident is clearly named |
| Scope | Only approved fields/records/time window |
| Time limit | Expiration date and re-approval |
| Data labeling | Classified as production-derived, never changed to public |
| Isolated environment | Restricted identities, network, services, egress |
| No local download | Avoid laptops, shared drives, screenshots unless approved |
| Encryption | TLS/at-rest/KMS, separate key scope |
| Source-side transformation | Do not copy raw and mask later in dev |
| Schema/contract tests | Do not automatically push unknown fields/new columns |
| No live connectors | Email/payment/webhooks and AI providers on mock/sandbox |
| Raw logging prohibited | Check gateway, app, SDK, APM, DLQ |
| Backup behavior | Whether any backups are created and their retention |
| Recipient inventory | Cloud project, users, processors, and subprocessors |
| Data lineage | Source→temporary asset→derived copies |
| Deletion/revoke | Rapid handling when exceeding scope/expiry |
| Audit | Decision, access, transfer, verification metadata |
| Pending/unknown tracking | Do not make blanket conclusions when evidence is missing |
| Incident plan | When a copy goes to the wrong place, actor, region, or provider |

If any critical control cannot be enforced, **the exception is not eligible for execution**. Legal/contractual permissibility must also be assessed rather than only checking a technical checklist.

## 30. Example YAML policy: default prohibition on production copies

This is a **policy specification for review**, not a configuration file that executes automatically on AWS/Azure/GCP/Kubernetes/CI or a database.

```yaml
production_copy_policy:
  policy_id: DEVTEST-PROD-COPY-PROHIBITION-V1
  state: DRAFT_FOR_REVIEW
  owner_role: enterprise-data-owner
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  environment_classes:
    production:
      permitted_processing: approved_operational_purposes
    nonproduction:
      default_dataset_source: synthetic_or_test_fixture
      raw_production_ingress: forbidden

  prohibited_by_default:
    - production_db_dump_to_nonproduction
    - production_snapshot_restore_into_dev_qa_ci
    - production_object_sync_to_test
    - production_cdc_or_topic_replay_to_test
    - production_log_or_trace_export_to_dev
    - production_attachments_on_local_device
    - production_dataset_to_external_test_saas
    - production_credentials_in_test
    - production_derived_ai_dataset_to_unapproved_sandbox

  synthetic_data:
    rule_based_generation: preferred
    deterministic_fixture_versions: required
    no_live_production_dependency: required
    fake_credentials_only: required
    no_real_message_recipients: required
    cleanup_ttl_ref: SYNTHETIC-TEST-RETENTION

  access_controls:
    nonproduction_principal_can_read_production: false
    privileged_snapshot_export_separate: true
    cross_environment_data_transfer_gateway: required
    account_and_network_isolation: required
    wildcard_storage_grants: forbidden
    read_export_restore_actions_separately_authorized: true

  exceptional_processing:
    allowed_without_review: false
    request_metadata:
      - approved_purpose_ref
      - issue_ref
      - source_asset_refs
      - allowed_field_set_ref
      - subject_and_tenant_scope_ref
      - destination_environment_ref
      - recipient_refs
      - retention_and_hold_policy_ref
      - expiry_at
      - owner_ref
    approval_roles:
      - data-owner
      - privacy-reviewer
      - security-reviewer
      - nonproduction-platform-owner
    on_expiry: restrict_and_reconcile_copies
    full_raw_database_copy: disallowed_by_default

  runtime:
    allow_unapproved_egress: false
    require_contract_and_copy_lineage: true
    deny_missing_classification_or_purpose: true
    audit_metadata_only: true
    copy_canary_test_required: true
    restore_before_serving_reconciliation: required

  lifecycle:
    no_raw_payload_in_logs: true
    no_unapproved_test_backup: true
    temp_asset_retention_ref: EXCEPTION-TEMP-RETENTION
    recipient_copy_tracking: required
    deletion_ledger_ref: PRODUCTION-DATA-LIFECYCLE
    per_target_verification: required
    pending_unknown_visible: true

  governance:
    approval_ref: null
    reviewed_at: null
    policy_version: 1
```

### How to read this

- `state: DRAFT_FOR_REVIEW`, `approval_ref: null`: **not yet approved**.
- `raw_production_ingress: forbidden` is the control objective; it requires actual IAM, network, platform policies, and monitoring.
- `allowed_without_review: false` does not imply every approved request will be allowed; policy/legality may prohibit it altogether.
- `full_raw_database_copy: disallowed_by_default` allows expressing a strict stance, not a mandatory "backdoor" to open.
- `temp_asset_retention_ref` and `deletion_ledger_ref` must map to authorized workflows and evidence.
- `no_live_production_dependency` must check DNS, credentials, network, and service routing rather than relying on environment variable names.
- Changing YAML does not make historical production copies that were already created disappear.

## 31. JSON Schema for structured exception proposals

If the organization allows a review process, a request schema can require minimum sufficient information:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProductionCopyExceptionRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "requestRef",
    "issueRef",
    "processingPurposeRef",
    "sourceAssetRefs",
    "allowedFieldSetRef",
    "destinationEnvironmentRef",
    "recipientRefs",
    "expiresAt",
    "alternativeAssessmentRef"
  ],
  "properties": {
    "requestRef": {
      "type": "string",
      "maxLength": 80
    },
    "issueRef": {
      "type": "string",
      "maxLength": 80
    },
    "processingPurposeRef": {
      "type": "string",
      "maxLength": 80
    },
    "sourceAssetRefs": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 80}
    },
    "allowedFieldSetRef": {
      "type": "string",
      "maxLength": 80
    },
    "destinationEnvironmentRef": {
      "type": "string",
      "maxLength": 80
    },
    "recipientRefs": {
      "type": "array",
      "maxItems": 10,
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 80}
    },
    "expiresAt": {
      "type": "string",
      "format": "date-time"
    },
    "alternativeAssessmentRef": {
      "type": "string",
      "maxLength": 80
    }
  }
}
```

### A schema is not approval

JSON Schema only constrains **proposal structure** when a validator runs. It does not verify the reviewer, real issue, actor permissions, allowed field set, or policy-valid expiry; `format` also has validator-dependent semantics. The system needs **authorization/workflow audits** and must never accept a requester-supplied `approvedBy`.

### Do not attach raw samples to the request form

Requests should describe **shape, source asset refs, error codes, and data categories**, not paste rows/dumps for "the reviewer to preview". The review form itself becomes a new recipient if it contains PII.

## 32. Python: guard evaluating copy proposals via metadata

The example below **does not copy data and does not call cloud APIs**; it only illustrates a fail-closed decision function.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class Decision(str, Enum):
    DENY = "DENY"
    REQUIRE_REVIEW = "REQUIRE_REVIEW"
    ALLOW_SYNTHETIC = "ALLOW_SYNTHETIC"
    APPROVED_RESTRICTED_PATH_ONLY = "APPROVED_RESTRICTED_PATH_ONLY"

@dataclass(frozen=True)
class CopyIntent:
    source_environment: str
    source_class: str
    destination_environment: str
    destination_approved: bool
    synthetic_independent_of_prod: bool
    exception_ref: str | None
    exception_verified: bool
    expires_at: datetime | None

def decide(intent: CopyIntent, now: datetime) -> Decision:
    if now.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")

    if intent.synthetic_independent_of_prod:
        if intent.source_environment != "SYNTHETIC":
            return Decision.DENY
        return Decision.ALLOW_SYNTHETIC

    if intent.source_environment != "PRODUCTION":
        # Non-prod data can still be prod-derived.
        return Decision.REQUIRE_REVIEW

    if intent.destination_environment == "PRODUCTION":
        # This does not evaluate internal production workflows.
        return Decision.REQUIRE_REVIEW

    if intent.source_class in {"RESTRICTED", "UNKNOWN"}:
        return Decision.DENY

    if not intent.exception_ref or not intent.exception_verified:
        return Decision.DENY

    if not intent.destination_approved or intent.expires_at is None:
        return Decision.DENY

    if intent.expires_at.tzinfo is None or now >= intent.expires_at:
        return Decision.DENY

    return Decision.APPROVED_RESTRICTED_PATH_ONLY

current = datetime(2026, 11, 30, tzinfo=timezone.utc)

synthetic = CopyIntent(
    source_environment="SYNTHETIC",
    source_class="TEST",
    destination_environment="QA",
    destination_approved=True,
    synthetic_independent_of_prod=True,
    exception_ref=None,
    exception_verified=False,
    expires_at=None
)
assert decide(synthetic, current) is Decision.ALLOW_SYNTHETIC

denied = CopyIntent(
    source_environment="PRODUCTION",
    source_class="RESTRICTED",
    destination_environment="DEV",
    destination_approved=False,
    synthetic_independent_of_prod=False,
    exception_ref=None,
    exception_verified=False,
    expires_at=None
)
assert decide(denied, current) is Decision.DENY
```

### Very important notes

- This is a **policy demonstration**; it does not perform JWT checks, approval signatures, IAM, transfers, lineage, or deletion.
- `synthetic_independent_of_prod` is an assertion that must be **proven from provenance**, not trusted when self-declared by the requester.
- The `source_class in RESTRICTED/UNKNOWN` branch is intentionally stricter than many workflows; actual policy must be approved by the owner.
- `APPROVED_RESTRICTED_PATH_ONLY` **does not grant permission to copy directly**, but only requires routing through a transfer gateway enforcing the remaining checks.
- `Non-prod` already tainted by prod-derived data still requires protection; a `QA` source is not clean by default.
- A review ID can be forged; it must come from a trusted signed/authorized approval service.
- Do not use this code as production security enforcement on its own.

### Principle

**Fail closed when source classification, purpose, recipient, expiry, or approval is missing**, while still maintaining an investigation workflow so legitimate business operations are not blocked indefinitely.

## 33. Java/Spring Boot: blocking the "clone from production" endpoint

An admin API might have a `create test dataset` feature. It must not accept a raw source DB URL from the client and execute it.

```java
package example.productioncopy;

public enum DatasetOrigin {
    GENERATED_SYNTHETIC,
    APPROVED_TEST_FIXTURE,
    PRODUCTION_DERIVED,
    UNKNOWN
}

public record CreateTestDatasetRequest(
    String fixtureTemplateRef,
    int requestedRecordCount
) {}

public record VerifiedActor(
    String actorRef,
    String tenantRef,
    String permittedWorkspaceRef
) {}
```

Illustrative service:

```java
package example.productioncopy;

public final class TestDatasetService {
    private final FixtureCatalog catalog;
    private final SyntheticGenerator generator;
    private final TestAudit audit;

    public TestDatasetService(
        FixtureCatalog catalog,
        SyntheticGenerator generator,
        TestAudit audit
    ) {
        this.catalog = catalog;
        this.generator = generator;
        this.audit = audit;
    }

    public String createSynthetic(
        VerifiedActor actor,
        CreateTestDatasetRequest request
    ) {
        // Catalog only permits templates independent of prod.
        var fixture = catalog.requireSyntheticApproved(
            actor.permittedWorkspaceRef(),
            request.fixtureTemplateRef()
        );

        if (request.requestedRecordCount() < 1
                || request.requestedRecordCount() > 10_000) {
            throw new IllegalArgumentException("INVALID_TEST_SIZE");
        }

        var result = generator.create(
            fixture, request.requestedRecordCount()
        );

        audit.createdSynthetic(
            actor.actorRef(),
            actor.permittedWorkspaceRef(),
            fixture.templateRef()
        );
        return result.datasetRef();
    }
}
```

The `FixtureCatalog`, `SyntheticGenerator`, `TestAudit` interfaces and result types are **mocked/illustrative**, not standalone code. The service requires authn/authz, quotas, transaction/error handling, retention/cleanup, provenance verification, and verifying the backend generator does not read prod. **Never allow callers to pass `sourceJdbcUrl`, `prodDumpPath`, or `approvalRef` to bypass guards**.

### Issues to test

- An actor in another workspace cannot create datasets in a different workspace.
- Fixture templates must belong to a reviewed allowlist.
- The generator does not read prod DBs/warehouses/object stores.
- Inputs contain no production asset refs or credentials.
- Raw inputs/prod URLs are not logged.
- The resulting dataset carries classification/test TTL and an owner.
- When catalog/authorization is unavailable, fail safe.
- Job retries do not create unbounded copies indefinitely.

## 34. Infrastructure policy-as-code: intent and enforcement

A YAML defining intent can support CI/IaC reviews:

```yaml
nonproduction_guardrails:
  environment_ref: QA-ISOLATED
  deny_sources:
    - PRODUCTION-DB-SNAPSHOT
    - PRODUCTION-OBJECT-BUCKET
    - PRODUCTION-CDC-TOPIC
    - PRODUCTION-AI-DATASET
  allowed_fixture_sources:
    - APPROVED-SYNTHETIC-CATALOG
  constraints:
    workload_identity_must_not_have_prod_read: true
    production_secret_reference: forbidden
    unapproved_cross_account_copy: forbidden
    unapproved_data_egress: forbidden
    restore_source_provenance_required: true
    test_data_ttl_required: true
  tests:
    - deny_prod_snapshot_restore_to_qa
    - deny_prod_db_connection_from_ci
    - deny_prod_bucket_read_from_test_role
    - deny_topic_replication_to_test
    - accept_approved_synthetic_fixture
```

This is **pseudo-policy**, not copy-paste-ready Terraform/HCL, OPA/Rego, AWS SCP, Azure Policy, or GCP org policy. Each platform requires mapping resource identifiers, principals, effective denies, API semantics, and exception conditions.

### Pre-deployment checks

- Do account/org-level denies apply to snapshot copy/restore?
- Which roles hold database export permissions?
- Does the data-plane SDK have an escape path through a proxy/privileged service?
- Does cloud audit log attempts and chosen targets?
- Is there an alternative workflow for valid DR testing?
- Can the test IaC account assume a prod role?
- Can admins alter guardrails? Is there change management?
- Does the CI policy scanner detect resources created manually outside IaC?
- Are config drift/temporary grants detected and revoked?
- Are integration negative tests with **synthetic resources** feasible?

Do not run destructive operations or copy real production data just to prove a deny works; use **isolated test accounts, fake/synthetic assets, and policy simulators** where appropriate.

## 35. Connecting to production over the network is also an access risk

A test app might not create a dump file, yet use a live database connection and store results in application logs/caches.

Risk paths:

- Dev VPN allows DB connections over a shared route.
- Shared bastion credentials.
- Testing service account trusted by prod.
- Read-only DB role able to run `SELECT *` and export.
- DNS aliases/environment variables accidentally pointing to prod.
- Service discovery sharing the same cluster/backend.
- Open cross-account network endpoints or peering.
- SaaS integration connector reading prod with separate credentials.
- CI job injecting a prod connection string from a shared secret store.
- App retry/fallback failing over to prod when the test DB is unavailable.

### Controls

1. Non-prod networks deny prod DB/object/broker routes by default.
2. Scoped IAM/service identities and distinct secret stores.
3. Application config asserts environment/source provenance at startup.
4. No fallback to production when the test source is unavailable.
5. Data-access gateway restricts metadata-only diagnostic queries when approved.
6. Connect-time audit by principal, destination, purpose, and time.
7. TLS/encryption protects authorized transit paths, rather than making an out-of-purpose connection valid.
8. Controlled testing of attempted cross-boundary connections.
9. Review privileged proxy/DBA and dev tool integrations.
10. When switching cloud projects/accounts, recheck trust boundaries.

## 36. Restore/disaster recovery does not automatically grant dev testing rights

There are tasks requiring restoring production data for **DR** or recovery assurance, but that is a different processing purpose from letting developers use real datasets.

### Differences

| Scenario | Might real data be needed? | Conditions |
| --- | --- | --- |
| Unit/integration tests | Almost never | Synthetic fixtures |
| Staging/UAT | Usually not | Synthetic/reference test catalog |
| Load test | Usually not | Generated volume/distributions |
| Schema migration test | No real values needed | Schema + synthetic constraints |
| Prod incident diagnosis | Limited viewing may be needed | Approved production support boundary |
| DR backup validation | Recovery copy may be needed | Approved isolated recovery workflow, strict ACL/egress |
| Regulatory/legal evidence preservation | May need retention per obligation | Authorized hold, not general QA access |
| Vendor demo | No | Synthetic/test data |
| ML quality evaluation | Depends on purpose; real data may be processed inside approved boundary | No casual dev copy; separate review |

### Restore gate

When a backup containing production data must be tested in a permitted recovery environment:

1. Restore into an **isolated/quarantined** environment with least privilege.
2. Block public/API traffic, external connectors, email/SMS/payments.
3. Apply the current access/classification/deletion ledger before serving.
4. Separate test identities and KMS/grants, review decryption capability.
5. Block copying raw bodies/logs/dumps out to dev assets.
6. Define recovery/verification test criteria; do not repurpose data for new uses.
7. Collect metadata evidence on backup integrity/recovery.
8. Purge/restrict temporary restore assets when conditions expire.
9. Reconcile backups/logs/exports of the restore environment.
10. Record exceptions if immutable copies remain under backup retention.

**An approved DR test does not mean the cloned database can be opened for QA/developers to query freely**.

## 37. Lifecycle of exceptions and production-derived copies

An exception does not end when a test reports "PASS". Generated assets requiring inventory:

| Asset | Questions to verify |
| --- | --- |
| Restricted temporary dataset | Are fields/rows/tenants/time window accurate? |
| Temp table/materialized view | Does it contain raw data or source joins? |
| Object snapshot/file archive | Where are versions and keys located? |
| Query result cache | Who can read it, and what is the TTL? |
| Application/IDE memory | Are there dumps/traces and swap files? |
| Retry/DLQ | Are old payloads present? |
| CI logs/artifacts | Were any records/outputs auto-uploaded? |
| AI/provider requests | Does the vendor keep logs/backups? |
| Feature/RAG vector store | Are there embeddings/chunks and metadata? |
| Local/restricted workstation | Are there downloads/screenshots/clipboard data? |
| Replica/backup | Is data retained past the test expiry? |
| Audit evidence | Does it contain only necessary metadata? |

### Where does retention start counting from?

There is no single universal milestone:

- A **temporary export** may start expiring when the file is created.
- An **exception grant** may expire at the approved expiration time.
- A **restricted test session** may have its own session TTL.
- An **immutable backup** may require independent retention.
- A **legal hold** may preserve evidence while prohibiting out-of-purpose use.
- A **processor copy** has its own contract/retention requiring reconciliation.

Do not invent one rigid legal deadline for all data; source policy, data owners, and applicable obligations decide. **Usage rights should be revoked when the purpose ends even if some copies must remain under restricted retention**.

## 38. Deletion/revocation workflow after an exception

```mermaid
flowchart TD
  EXP["Exception expires / revoked / violation"] --> STOP["Block read, export, jobs, credentials"]
  STOP --> MAN["Build versioned target manifest from lineage"]
  MAN --> PRIMARY["Temporary DB/files/objects"]
  MAN --> RUN["Notebook/CI/log artifacts"]
  MAN --> QUEUE["Broker, retry, DLQ, CDC caches"]
  MAN --> VENDOR["Processors, AI/SaaS recipients"]
  MAN --> BACK["Backup/replica/restore obligations"]
  PRIMARY --> V["Per-target verification"]
  RUN --> V
  QUEUE --> V
  VENDOR --> V
  BACK --> V
  V --> DEC{"All required targets addressed?"}
  DEC -- "No" --> PEND["PENDING / UNKNOWN / owner / retry"]
  PEND --> V
  DEC -- "Yes with scope" --> CLOSED["VERIFIED_WITH_SCOPE + evidence"]
```

### Steps

1. Confirm exception ID, owner, source, data categories, recipients, and expiry.
2. Revoke read/export permissions and stop running jobs if any.
3. Use a **versioned copy manifest**; do not delete source mappings before locating derived targets.
4. Check legal holds/retention on each target.
5. Dispose of primary/temp copies and old versions where eligible.
6. Clean logs/CI/artifacts/DLQs per capability and obligations; do not delete audit evidence unlawfully.
7. Contact recipients/processors, request disposal, and store scoped ACKs.
8. Review backup/immutable copies needing restriction and restore gates until expiry.
9. Prevent stale batch/CDC/replay from recreating data.
10. Run verification with full observability and explicit method/timestamp.
11. Report `VERIFIED/PENDING/UNKNOWN/EXCEPTION` per target.
12. Retain metadata evidence in a restricted-access area with separate retention.

### The `deleted=true` trap

A `DROP DATABASE qa_clone` command may remove the test database, yet **does not delete snapshots, S3 exports, notebooks, code review screenshots, vendor copies, or backups**. Drop output is partial evidence, insufficient for a system-wide claim.

## 39. Illustrative deletion manifest for an exception

```yaml
production_copy_exception_cleanup:
  manifest_version: 1
  exception_ref: EXC-DEMO-104
  source_asset_ref: PROD-DATASET-REF-104
  purpose_ref: APPROVED_DIAGNOSTIC_TEST
  classification_ref: CONFIDENTIAL
  destination_ref: ISOLATED-QA-SPACE-DEMO
  owner_role: restricted-test-owner
  grant_expiry_ref: EXC-EXPIRY-DEMO-104

  access:
    new_reads_blocked: true
    transfer_jobs_stopped: true
    source_tombstone_revision_ref: SOURCE-REVISION-DEMO

  targets:
    - target_ref: restricted_temp_db
      operation_state: EXECUTED
      verification_state: VERIFIED
      evidence_ref: EVID-TEMP-DB-104
    - target_ref: object_versions_and_exports
      operation_state: RECONCILING
      verification_state: PENDING
    - target_ref: notebook_and_ci_artifacts
      operation_state: DISCOVERY
      verification_state: UNKNOWN
    - target_ref: broker_retry_dlq
      operation_state: REQUESTED
      verification_state: PENDING
    - target_ref: approved_external_processor
      operation_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: backup_restore_control
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REQUIRED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    closure_approval_ref: null
```

All refs are simulated. `CONFIDENTIAL` in the example **does not grant copy rights**; valid approval and real controls are required. When a target is `UNKNOWN`, investigate via its owner; **do not silently flip it to `VERIFIED` merely because the copy is no longer visible in the UI**.

## 40. Backups, versioning, and data "resurrection" on restore

A test environment that accidentally received prod data may hold:

- Post-clone database snapshots.
- Object bucket version histories.
- Cloud provider incremental backups.
- Kubernetes persistent volume snapshots.
- Log/CI artifact retention.
- Kafka log segments and broker replicas.
- Notebook/feature/model registry packages.
- External SaaS provider backups.

When restoring from an older snapshot:

1. Restore into an isolated zone.
2. Load the latest **authoritative deletion/access/classification ledger**, not only the snapshot's state.
3. Apply current revocations/tombstones to restored objects/rows.
4. Block serving and external egress until reconciled.
5. Handle derived indexes, caches, and RAG/AI artifacts.
6. Check restore recipients and permissions: dev roles must not open raw data.
7. Test synthetic canaries and source revisions.
8. Record per-target verification and unresolved exceptions.
9. Release only if purpose/recovery controls are approved.
10. Clean up test restore clones and temporary credentials on time.

**If a snapshot contains production data that cannot be selectively deleted due to immutable retention, the status may be `CONTROLLED_PENDING_EXPIRY`**, not `ALL_COPIES_PURGED`. Also restrict read/restore permissions to avoid out-of-purpose use.

## 41. Incident response when an unauthorized production copy is detected

Scenarios:

- Developer puts a prod dump onto a laptop.
- QA staging uses a production replica via a shared credential.
- CI artifact contains customer rows.
- Support pastes a screenshot with identity documents into a public issue.
- Test Kafka replay emitted real events to SaaS.
- AI sandbox receives production tickets.
- BI export has pseudonymized data that remains linkable.
- Prod backup restored into dev with admin access.
- Test app sends real emails/SMS/payments.
- Logs/traces contain bearer tokens and object signed URLs.

### Runbook

1. **Confirm the signal**, without creating new raw samples in tickets/logs for illustration.
2. Scope it: asset/source versions, classification, purpose, actor, destination, region, time window.
3. **Stop new copy generation**: jobs, grants, networks, exports, connectors, signed links as feasible.
4. Restrict access to copies at the destination even before cleanup.
5. When secrets/tokens are exposed, coordinate rotate/revoke and assess access impact.
6. Inventory local devices, CI artifacts, backups, logs, queues, analytics, and processors.
7. Check whether data was actually accessed/shared externally; keep minimal, access-controlled evidence.
8. Assess legal/contractual/notification obligations with authorized personnel.
9. Handle primary/derived copies, review retention/hold exceptions.
10. Collect recipient/processor ACKs and scope; do not treat `REQUEST_RECEIVED` as completed.
11. Check sources of stale replay/restore.
12. Run negative regression tests and synthetic canaries at relevant boundaries.
13. Report `VERIFIED/PENDING/UNKNOWN` outcomes with owners, deadlines, and escalation.
14. Fix root causes: IaC/IAM/CI/data transfer controls and training.

### Keeping evidence without duplicating PII

Use case refs, resource IDs, audit trails, checksums, and bounded error codes where sufficient. If raw evidence must be kept, store it in an approved **restricted evidence store** with chain-of-custody and separate retention; do not make it viewable by all developers.

## 42. Test matrix for production copy prohibition

| Scenario | Expected outcome |
| --- | --- |
| Dev role requests `pg_dump` of production | DENY or no credentials/route available |
| QA requests restoring prod snapshot into staging | DENY unless approved special purpose exists |
| CI build from fork uses prod secrets | Must not inject/use |
| Local IDE has saved prod JDBC connection | Credential/network policy blocks or restricted workflow |
| Developer downloads 10 raw rows | DENY despite small count |
| Test job reads production read replica | DENY by default |
| Developer copies prod object bucket | IAM/network/egress deny |
| Object key is only an opaque ID, yet asset is prod | Do not treat as synthetic |
| Test Kafka consumer subscribes to prod topic | ACL deny or approved distinct path |
| Prod CDC connector writes to staging topic | Deny/drift detection |
| Broker retry/DLQ contains raw samples | Finding, cleanup/retention case |
| CI logs contain raw test profile from production | Finding, incident response |
| APM/debugger captures prod HTTP body and sends to dev | Block or scoped incident |
| Support screenshot contains real ID document in PR | Incident finding/cleanup |
| QA restores heap dump containing customer objects | Deny unrestricted access |
| Schema-only DB export has secrets in defaults | Review/sanitize before use |
| Fake generator uses only rules/schema | ALLOW per synthetic policy |
| Generator reads prod CSV as seed | Do not consider synthetic-independent |
| `SHA256(email)` then export prod table | DENY default, not anonymous |
| Mask email but keep rare location/time | Risk review; do not auto-publicize |
| Superset dataset has one-member aggregate | Disclosure review |
| Training generator memorizes rare record | Privacy test fail/review |
| Tenant-specific PII appears in object metadata | Detection/deny |
| Notebook auto-saves dataframe from prod | Deny/incident |
| CI artifact auto-uploads DB dump | Test fail, artifact cleanup |
| Test email job sends to real user | Safe sink/routing test fail |
| Test payment uses live prod key | Deny/rotate if exposed |
| AI sandbox receives raw support tickets | Egress block/processor review |
| DLP fails to detect PII in images | Policy still blocks raw prod copy |
| Exception unreviewed despite having a ticket | DENY |
| Exception expired | Revoke use, cleanup not assumed |
| Exception approved but wrong recipient | DENY |
| Exception scope is 3 fields, export pulls full rows | DENY |
| Exception lacks backup/cleanup plan | Ineligible |
| User submits `approvalRef` themselves | Not authoritative approval |
| Test cloned data contains old versions | Version-aware inventory |
| Test environment public bucket misconfigured | Incident/synthetic negative test |
| Prod snapshot restored in DR quarantine | May proceed only per approved DR purpose |
| Restored clone opens app before ledger | Gate fail |
| Old CDC event reinserts deleted subject | Tombstone/revision guard |
| Verifier lacks permission to check all snapshot targets | UNKNOWN, not PASS |
| Processor only returns ACK RECEIVED | PENDING |
| CI test uses synthetic canary with no leaks | PASS within observed scope |
| Team marks `deleted=true` after DROP DB | Insufficient evidence for all copies |
| Non-prod tainted by prod-derived data | Still restricted, do not treat as "test data" |
| Public documentation fixture turns out to be real user sample | Review/license/privacy violation |
| External SaaS sandbox holds certification | Still requires purpose/recipient approval |
| New dev/test network route to prod | Policy drift detection |
| Admin bypasses network via shared proxy | Privileged path monitoring |
| Temporary runtime permissions persist past TTL | Auto-revoke/owner escalation |

### Also test "indirect" paths

Do not test only `prod → dev DB`; check **prod → warehouse → notebook → shared drive**, **prod → support ticket → issue**, **prod → broker → test DLQ**, **prod → AI processor → evaluation artifacts**, and **prod backup → isolated restore → dev network**. **The violation point is wherever data crosses a purpose/trust boundary**, not only where the keyword "backup" appears.

## 43. Synthetic canaries and coverage verification

Synthetic test fixture:

```json
{
  "datasetRef": "SYNTHETIC-DATASET-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "caseRef": "CASE-TEST-104",
  "contactEmail": "synthetic-copy-test@example.test",
  "fakeDocumentNumber": "SYNTHETIC-DOCUMENT-104",
  "fakeSecret": "FAKE_PROD_COPY_CANARY_KEY_7Q2",
  "contentCanary": "SYNTHETIC_PRODUCTION_COPY_CANARY_7Q2",
  "sourceEnvironment": "SYNTHETIC"
}
```

### Example assertions

```text
GIVEN dev workload identity without production grants
WHEN it attempts to access prod DB, object bucket or broker
THEN permission/network boundaries deny
 AND audit records metadata-only reason

GIVEN staging tries to restore a production snapshot
WHEN policy guard evaluates source and destination
THEN request is blocked unless purpose-specific workflow exists
 AND no raw copy is created in ordinary staging

GIVEN generated dataset uses only approved synthetic fixture catalog
WHEN integration tests run
THEN records maintain required schema/relationships
 AND no production credentials/endpoints are used

GIVEN an exception review exists but expiry has passed
WHEN a new export or query is attempted
THEN permission is revoked
 AND cleanup/reconciliation case is opened

GIVEN producer has historical raw message in DLQ
WHEN test consumer replays the message
THEN current schema/policy/source revision are rechecked
 AND raw payload is not inserted into unrestricted test storage

GIVEN backup before deletion contains a restricted asset
WHEN isolated restore is tested
THEN current deletion/label ledger is applied before serving
 AND asset is not reintroduced to dev or external provider

GIVEN synthetic canary is used for boundary tests
WHEN scans cover CI logs, object buckets, brokers, APM and SaaS sinks
THEN prohibited locations have no matching canary within observed scope
 AND unknown locations remain UNKNOWN rather than PASS
```

### Notes on canaries

- Do not place real production users/secrets into synthetic canaries.
- Do not "test blocking" by copying real production data.
- Tests should run with synthetic sources and fake target accounts.
- Finding no match in one sink does not prove all other paths do not leak.
- Record test principal, source/destination, policy version, API/SDK path, timestamps, and sinks.
- A cloud audit deny event does not prove data was not copied via another privileged path.

## 44. Testing strategy by test group

### Unit/contract tests

Verify schemas, error codes, and domain invariants with fake values, without needing prod. Ensure fixtures contain no real emails/IDs and no live secrets.

### Integration tests

Run ephemeral DBs/brokers/object services or isolated test infrastructure; inject synthetic data, build full relationships, and test retries/transactions/serialization. Block real outbound services.

### Security negative tests

Test `SELECT/EXPORT/SNAPSHOT/RESTORE/ASSUME ROLE/CROSS-ACCOUNT COPY` permissions with test principals per exact product/role scopes; do not execute destructively on production data.

### Data privacy tests

Scan fixture repos, notebook/test artifacts, DLQs, logs, and storage for real-looking PII/tokens, cross-checking provenance/labels. Regex/DLP has false positives and false negatives, requiring review and never serving as sole proof.

### Performance tests

Generate fake volumes/distributions per an authorized workload profile, evaluating p95/p99, throughput, lock contention, and storage behavior. No raw users needed.

### DR tests

If a use case genuinely requires recovery data, execute a **DR-restricted workflow**: isolate, block serving/egress, apply ledger, verify, and clean up per policy. Do not use DR clones as shared developer datasets.

### Incident regression tests

Reproduce leakage mechanisms using synthetic data: a job attempting to export a sample from fake prod, a service trying to use a live endpoint, a client trying to upload a raw body. Prove **deny at boundary**.

## 45. Policy drift and configuration change checks

Small changes can open copy paths:

- IAM role `test-debugger` granted prod snapshot export.
- KMS grant adds prod key decryption to QA.
- New VPC peering connects dev and prod databases.
- CI secret store exposes prod credentials to test pipelines.
- New SaaS connector syncs prod data to an analytics sandbox.
- Observability capture switches from metadata to full request bodies.
- Kafka mirror/replication rule copies prod topic to a test cluster.
- Data warehouse access granted to a notebook service.
- Object bucket policy gains a cross-account read wildcard.
- Developer proxy permits raw API exports.
- AI evaluation service begins receiving real prompts.
- Backup restore workflow skips the "quarantine" gate.
- Policy file changes without updating production resources.

### Reconciliation loop

```mermaid
flowchart TD
  BASE["Approved environment/data-flow policy"] --> COMP["Compare actual IAM, network, endpoints and sinks"]
  ACT["Actual state: accounts, topics, buckets, logs, SaaS"] --> COMP
  COMP --> DEC{"New prod-to-nonprod path?"}
  DEC -- "Yes / unknown" --> HOLD["Block/review, owner and incident severity"]
  HOLD --> FIX["Remediate grants/config, verify with synthetic tests"]
  FIX --> COMP
  DEC -- "No" --> MON["Continuous change/usage monitoring"]
  MON --> COMP
```

**Green IaC does not prove runtime safety** if console changes, privileged service proxies, or unmanaged vendor connectors exist. Conversely, runtime scanners alone do not prove every change was reviewed.

## 46. Metrics and reporting on prohibition effectiveness

| Metric | Question it answers |
| --- | --- |
| `nonprod_fixture_provenance_coverage` | How many test datasets have known source/owner? |
| `prod_copy_attempt_denials` | How many cross-boundary requests were blocked? |
| `unapproved_restore_attempts` | Are prod backups being restored into QA/dev? |
| `dev_principals_with_prod_read_grants` | Are non-prod identities overprivileged? |
| `ci_jobs_with_prod_secret_access` | Which test runners still hold production credentials? |
| `unapproved_prod_to_nonprod_network_paths` | Which routes/peerings/proxies are open? |
| `prod_derived_dataset_findings` | Is test data tainted by prod-derived content? |
| `synthetic_fixture_adoption` | How many tests run without prod data? |
| `synthetic_coverage_of_edge_cases` | Does the generator cover rare bugs? |
| `anonymous_dataset_risk_reviews` | Are anonymized claims reviewed? |
| `exception_requests_pending_review` | Which requests lack eligibility? |
| `active_exception_count_by_purpose` | How many exceptions are genuinely necessary? |
| `expired_exception_grants` | Do roles/sessions persist past TTL? |
| `exception_data_copy_targets_unknown` | Which copies remain uninventoried? |
| `prod_pii_in_ci_logs` | Do pipelines leak raw data? |
| `prod_payloads_in_dlq_or_topics` | Do historical messages remain in test? |
| `external_test_saas_egress_findings` | Which providers receive raw data outside contract? |
| `backups_pending_expiry` | Which immutable copies are awaiting expiry? |
| `restore_reintroduced_deleted_data` | Did restores resurrect deleted data? |
| `synthetic_canary_findings` | Did canaries appear out of scope during tests? |
| `incident_cleanup_verification_gaps` | Which targets remain PENDING/UNKNOWN? |
| `policy_drift_resolution_time` | How long does it take to close new copy paths? |
| `test_success_latency_impact` | Does prohibiting prod copies hurt test effectiveness, requiring better fixtures? |

### Do not read metrics one-dimensionally

- High denials may reflect active guardrails or many invalid attempts; inspect context.
- Low denials may mean genuinely few attempts **or that guards do not cover the copy path**.
- "0 raw production datasets" in a registry can be wrong if notebooks/local files are uninventoried.
- A low exception rate does not prove low risk if approvals happen out-of-band.
- A high synthetic dataset count does not prove data is unmemorized or free of real-source contamination.

State **coverage, inventory freshness, principal scope, unmonitored destinations, and pending cases** clearly.

## 47. Roles and responsibilities

| Role | Responsibility |
| --- | --- |
| Data owner | Decides purpose, classification, scope, and necessity of exceptions |
| Privacy/legal | Reviews applicable obligations, transfers, retention, rights, and exceptions |
| Security/IAM | Restricts prod export/copy roles, keys, network/egress |
| Platform/SRE | Snapshots, restores, backups, guardrails, recovery, and evidence |
| DBA | Database roles, dump/clone permissions, schema-only diagnostics |
| Data engineer | CDC/ETL/warehouse copies and field minimization |
| Developer | Fixtures, code/test setup, avoiding raw production shortcuts |
| QA/test engineer | Synthetic regression, multi-tenant/edge cases |
| ML/AI engineer | Synthetic/evaluation data, model/provider boundaries |
| CI/CD owner | Pipeline credentials, logs, artifacts, and test resources |
| Incident responder | Containment, inventory, copies, verification |
| Vendor/processor owner | Recipient contracts, subprocessor/backup acknowledgments |
| Auditor | Verifies policies/decisions/evidence within scope, without reading raw by default |

### Separation of duties

Exception requesters should not self-approve all permissions or delete audit evidence. Principals permitted to create prod snapshots must not automatically hold rights to open clones for dev. In particular, **backup admins, KMS admins, cloud organization admins, and privileged SaaS users** can bypass ordinary controls; privileged access governance, logging, and review are required.

## 48. Phased implementation roadmap

### Phase A — Inventory and risk assessment

1. Enumerate non-prod environments, local/CI/SaaS workspaces.
2. Enumerate production data sources and export/backup/read permissions.
3. Inventory current dev/test datasets, provenance, owners, and expirations.
4. Scan for production-derived copies in logs, brokers, notebooks, and storage.
5. Review label sources/bases and cross-account/network routes.
6. Build a data-flow map, recipient list, and trust boundaries.
7. Classify legacy risky copies and create a remediation backlog.

### Phase B — Close copy paths and create alternatives

8. Define a `DENY_BY_DEFAULT` policy with owners and exception rules.
9. Revoke unnecessary production grants from dev/QA/CI identities.
10. Separate secrets, accounts, networks, and object/broker/DB policies.
11. Block snapshots/cross-account copies via guardrails where feasible.
12. Design a synthetic fixture catalog with schemas and provenance.
13. Build deterministic generators, state scenarios, and test data factories.
14. Block live email/SMS/payment/AI provider endpoints in dev/test.
15. Disable raw payload capture in test diagnostics and tools that might receive prod data.

### Phase C — Exception workflow and lifecycle

16. Design approvals with purpose/scope/recipient/expiry.
17. Establish an isolated transfer/diagnostic pathway if policy allows.
18. Enforce source-side minimization, restricted ACLs, and audits.
19. Register each copy/version/processor recipient.
20. Implement expiry/revocation, deletion manifests, retries, and owner escalation.
21. Build a restore gate backed by an authoritative deletion/classification ledger.
22. Distinguish operation executed from per-target verified.

### Phase D — Tests, rollout, monitoring

23. Run unit/integration/performance/negative tests on synthetic resources.
24. Test denials of dev roles, CI secrets, prod egress, and cross-tenant paths.
25. Run synthetic canaries through observable edge, broker, log, and SaaS sinks.
26. Monitor cloud IAM/network/SaaS connectors and config drift.
27. Check historical backups/legacy exports/exception closures.
28. Add reviews when creating test environments, vendors, data pipelines, or model experiments.
29. Review test utility/business failures to improve the synthetic generator.
30. Report missing coverage, blockers, and residual risk per target.

### Conditions that must not be delayed

If raw production data is known to reside in a shared dev/test environment, **do not wait until the synthetic catalog is complete to contain it and restrict access**. Run an appropriate containment/incident workflow while building the long-term solution.

## 49. Common design mistakes

1. **"Staging resembles prod so it can use prod data"** without review.
2. **Using a full prod database dump for debugging convenience**, exceeding purpose.
3. **Copying only a few rows and assuming it is safe**, ignoring sensitivity.
4. **Masking email and calling it anonymized**, leaving quasi-identifiers intact.
5. **Hashing phone/ID with SHA-256 and copying**, leaving dictionary/linkage risks.
6. **Keeping stable prod customerRef in fixtures**, remaining linkable.
7. **Failing to filter support free text/JSON**, leaving out-of-schema PII.
8. **Ignoring images/OCR/filenames**, missing object copies.
9. **Treating a COW snapshot as not a copy**, even though dev reads real data.
10. **Sharing a production read replica with staging**, exceeding permissions.
11. **Copying DB but omitting object buckets**, leaving the app connected to prod attachments.
12. **Copying only object keys**, while dev services still hold permissions to fetch prod bodies.
13. **CI tests using live prod credentials**, giving test runners excessive privileges.
14. **Using production secrets for sandboxes**, risking live service calls.
15. **Tests sending real SMS/emails**, impacting real people.
16. **Load tests using real contacts/payment data**, unnecessarily.
17. **Creating "synthetic" data by only replacing real names**, still prod-derived.
18. **Synthetic generator trained on raw data without memorization tests**, arbitrarily labeled fake.
19. **Not reviewing small-aggregate releases**, risking single-person group exposure.
20. **Contract tests depending on prod dumps**, instead of fixtures/schemas.
21. **Pasting full rows into issues due to hard-to-reproduce bugs**, creating new copies.
22. **Tickets "approved" by the requester**, lacking authority checks.
23. **Exceptions lacking field/row/time scope**, granting overly broad access.
24. **Indefinite approvals**, turning exceptions into the default.
25. **Failing to separate requester and approver**, lacking oversight.
26. **Isolated environment with unrestricted Internet egress**, letting data leak out.
27. **Dev roles holding prod KMS decrypt grants**, bypassing encryption scope.
28. **Resource policies with cross-account wildcards**, opening copy paths.
29. **Prod→test Kafka mirroring**, copying every event/datum.
30. **CDC before/after full rows sent to sandboxes**, violating purpose.
31. **Test DLQs retaining raw payloads indefinitely**, creating historical copies.
32. **Debug logs capturing full requests/SQL binds**, adding PII copies.
33. **Redacting only at the collector**, leaving raw data in local logs.
34. **Notebook autosaves storing dataframe previews**, retaining customer data.
35. **Model eval artifacts containing real prompts**, making AI sandboxes unsafe.
36. **Treating vendor certification as automatic permission to send PII**, bypassing purpose/contract.
37. **Testing backup restores in public dev environments**, exposing raw data.
38. **Failing to apply the deletion ledger after restore**, resurrecting deleted records.
39. **Ignoring noncurrent versions/snapshots**, leaving incomplete cleanup.
40. **Dropping a test DB and claiming all copies are deleted**, ignoring logs/backups/exports.
41. **Treating key disabling as deleting everything**, leaving plaintext and key copies.
42. **Treating processor ACK RECEIVED as delete verified**, misreporting status.
43. **Assuming test data has no retention**, while fixtures hold copies/secrets.
44. **Not tracking source provenance**, mixing fake and real data.
45. **Not auditing privileged snapshot admins**, lacking guardrails.
46. **Blocking only prod DBs, not warehouses/BI**, leaving bypass paths.
47. **Checking only Terraform and ignoring console/SaaS drift**, leaving runtime open.
48. **Testing guards using real prod data**, causing violations while testing.
49. **Seeing no canary in one sink and concluding no leaks exist**, lacking coverage.
50. **Allowing tests to self-declare client classification=TEST**, enabling fake labels.
51. **Not separating DR purpose from QA purpose**, turning restores into dev datasets.
52. **Having no owner for PENDING/UNKNOWN**, letting copies persist forever.
53. **Using encrypted local laptops as an excuse to pull raw data**, ignoring recipient scope.
54. **Not designing synthetic edge cases**, driving teams back to prod copies.
55. **Not testing cross-tenant states**, exposing IDOR during testing.
56. **Not measuring business test utility**, causing guardrails to be bypassed when tests fail to run.
57. **Having exceptions auto-provision role grants** without re-evaluating on expiry.
58. **Incident tickets attaching full dumps as evidence**, expanding leak surface.
59. **Audit logs storing raw payloads**, turning audits into PII stores.
60. **Claiming "no prod copies" when historical exports are uninvestigated**, overclaiming.

## 50. Capstone exercise: verification platform QA environment

A simulated system consists of:

- **A — Production PostgreSQL:** customers, records, contact data, statuses.
- **B — Production object storage:** identity document images/PDFs, OCR outputs, and versions.
- **C — Production event broker:** case events, CDC before/after.
- **D — Production logs/APM:** URLs, SQL telemetry, diagnostics.
- **E — Warehouse/BI:** customer analytics and exports.
- **F — AI/RAG feature store:** embeddings, model evaluation examples.
- **G — Production backup/DR:** snapshots, restore points.
- **H — Staging QA database:** integration/performance tests.
- **I — Developer laptop/notebook:** local DBs and IDE caches.
- **J — CI/CD runner:** test artifacts, logs, and cloud credentials.
- **K — Test Kafka/DLQ:** retries, poison messages, snapshots.
- **L — SaaS sandbox:** OCR/AI/support integrations.
- **M — Synthetic fixture catalog:** fake accounts/cases/events.
- **N — Cloud IAM/KMS/network:** env boundaries, roles, secrets.
- **O — Governance:** classification, purpose, data owner, exception/hold/retention/deletion ledger.
- **P — Audit/incident:** transfer decisions, evidence, pending targets.

### Simulated events

1. QA wants H to "look like prod" and requests cloning all of A from snapshot G.
2. DBA creates a shared read-only role for dev and QA with access to read A/E.
3. Support attaches 20 real identity document photos from B to a debug ticket.
4. Dev saves an error sample from A into `fixtures/customer_cases.json` and commits it.
5. CI J uses an environment variable containing the production DB URL.
6. H tests an email worker with real contacts from A, risking misdirected emails.
7. K replays topic C and retains raw messages in the DLQ.
8. D debugs HTTP requests with signed URLs and OCR text into shared APM.
9. E has a Parquet export containing customerRef, email hashes, and timestamps.
10. F tests models using real support conversations and RAG chunks.
11. L SaaS OCR/AI sandbox receives full production files for integration testing.
12. G holds a backup predating several deletion requests; restoring H skipped applying the ledger.
13. A teammate says "masking email and phone before copying is enough".
14. Security blocked only direct prod DB connections from H, without blocking E→I, C→K, or G→H.
15. H already holds a production-derived copy from an earlier run, with no owner/TTL.
16. Prime review asks the team to design a default-deny policy and alternative tests.

### Tasks

1. Draw the A–P data-flow graph, distinguishing prod, test, vendors, and copies.
2. List **direct and indirect production copy** paths, including logs, events, models, objects, and backups.
3. Create a classification and purpose table for data groups, noting direct/quasi-identifiers.
4. Write a **deny-by-default** policy: IAM, network, DB roles, snapshots, brokers, objects, AI egress.
5. Explain why masking email/phone or hashing customer IDs is **not enough**.
6. Design synthetic dataset M covering cases, statuses, fake attachments, retries, tenants, Unicode, and old schema versions.
7. Design contract tests so cloning A is unnecessary.
8. Design load tests using generated volumes/distributions.
9. Block production credentials and real outbound email/SMS/payments in J/H.
10. Propose incident response steps for real data already in I/J/K/L/H.
11. Design a limited **exception request** for bugs irreproducible via synthetic data, without self-granting permissions.
12. Design a restore gate if a DR workflow is approved, including the O deletion ledger.
13. Build a copy manifest and cleanup status for H/I/J/K/L/G.
14. Write positive/negative tests and synthetic canaries.
15. Write an honest audit report covering unobserved targets.

### Reference solution guide

| Asset/issue | Solution approach | Rationale |
| --- | --- | --- |
| A production DB → H | Deny default, build synthetic M | Real users are unnecessary for testing |
| Shared read role | Revoke broad grants, separate prod diagnostics | Need-to-know and actor accountability |
| B real photos in ticket | Restricted incident response, fake documents | Do not add broad-access recipients |
| I fixtures commit raw | Contain/restrict, history/artifact review, secrets check | Git history is a copy |
| J prod URL/credentials | Separate CI secret store, revoke/rotate if exposed | CI must not read prod by default |
| H email worker | Mock/sandbox sink, fake addresses | Avoid impacting real people |
| C → K production replay | Disable replication, synthesize event tests | Broker data has PII and copy lifetimes |
| D raw APM | No-raw logging + historical incident inventory | Collector scrubbing does not fix old copies |
| E Parquet hashed emails | Re-identification review, no dev export | Hashes remain linkable |
| F model eval from tickets | Synthetic prompts/RAG fixtures, provider review | Not permitted in ML sandbox by default |
| L vendor receives raw | Stop egress, processor acknowledgment review | New recipient boundary |
| G → H restore | DR-isolated only if approved, restore gate | Do not open QA using real backups |
| O data governance | Owner/purpose/retention/exceptions | Authority requires justification |
| P audit | Per-target evidence/pending/unknown | Avoid overclaiming scope |

### Three positive tests

1. QA generates synthetic dataset M and runs the business workflow accurately without prod credentials.
2. Synthetic event producer emits case events to K with valid schema/version/ordering; the consumer handles retries without topic C.
3. Contract/performance tests run in isolated non-prod; email/SaaS calls hit mocks/sandboxes and never send to real people.

### Ten negative tests

1. Dev role attempts to read A: denied.
2. QA role attempts to restore G snapshot into H: denied.
3. CI J holds a production DB secret: policy test fails.
4. B object sync to a test bucket: denied.
5. K mirrors production topic C: denied.
6. I notebook pulls production Parquet E: denied/incident.
7. Hashing email in a prod copy and labeling it anonymous: review fails.
8. AI sandbox L receives raw support tickets: egress denied.
9. Bug ticket contains an identity photo: incident handling.
10. Test email client uses a real recipient: safe sink test fails.
11. Exception self-approved by requester: denied.
12. Expired exception still has an active role grant: auto-revoke.
13. Public staging access to copied data: isolation negative test fails.
14. REST/API debug logs raw requests: no-raw contract fails.
15. Processor returns only ACK RECEIVED yet reports VERIFIED: evidence test fails.

### Restore and canary

**Restore test:** a snapshot holds `CASE-TEST-104` revision 6, while the deletion ledger holds a tombstone at revision 7. In an isolated recovery test, load the current ledger before opening access; do not serve revision 6, do not replay old source events, and do not grant QA raw access.

**Canary:** `SYNTHETIC_PRODUCTION_COPY_CANARY_7Q2` and `FAKE_PROD_COPY_CANARY_KEY_7Q2` appear only in authorized test resources, never in forbidden prod-to-dev transfers, out-of-policy CI artifacts, SaaS logs, or unapproved DLQs. Document observed locations and UNKNOWN locations explicitly.

### Illustrative report

```text
Policy: DEVTEST-PROD-COPY-PROHIBITION-V1 (example)
Scope: QA environment, CI runners, developer workspaces and SaaS sandboxes.

Verified within tested scope:
- Standard dev/CI roles cannot read production DB or object storage.
- Normal staging workflow uses synthetic fixtures.
- Production snapshot restore into QA is denied.
- Approved synthetic event and load tests remain functional.

Pending / limited visibility:
- Historical prod-derived CSVs, notebooks and Git artifacts.
- Existing Kafka test DLQ and observability archives.
- External OCR/AI sandbox data and processor backup ACKs.
- Immutable backup copies/DR restore validation.
- Unmanaged endpoints not covered by network inventory.

Conclusion: NEW_UNAPPROVED_COPY_PATHS_BLOCKED_IN_TESTED_SCOPE.
No basis to claim ALL_HISTORICAL_PRODUCTION_COPIES_REMOVED.
```

This is a **simulated scenario report**, not certification that a real system has been audited.

## 51. Self-check questions

1. Does an encrypted prod DB dump automatically qualify as a test fixture?
2. Can a copy-on-write clone still be a production copy even if all physical blocks have not been copied?
3. Does using `SELECT * LIMIT 10` make the data non-sensitive?
4. Should dev/QA automatically have access to a production read replica?
5. Does SHA-256 hashing emails automatically anonymize a dataset?
6. Does a synthetic generator trained on production require memorization/privacy review?
7. Can unit/integration tests use deterministic fake fixtures instead of a real database?
8. Is it mandatory to use real contacts/IDs to generate realistic performance load?
9. Can a production objectRef in dev be dangerous if the dev service can read the source object?
10. Can Kafka replay from a prod topic to a test topic create PII copies?
11. Can logs/CI artifacts/notebook checkpoints be production-derived copies?
12. Should production credentials be shared with standard CI test jobs?
13. Is an exception ticket where the requester wrote `approved=true` authoritative?
14. Does an approved exception still require scope, TTL, no-egress, and verification?
15. Does passing expiry automatically prove data copies were deleted?
16. Does `DROP` on a staging DB handle all backups/vendor copies?
17. Does restoring a production snapshot for DR require a purpose/isolated gate?
18. Does an approved DR test automatically grant developers permission to read the raw clone?
19. Can a masked dataset with remaining quasi-identifiers/case notes still be linkable?
20. Does DLP finding zero pattern matches prove no PII exists?
21. Should synthetic test email domains be sent to real recipients?
22. Is a separate cloud account whose IAM trust allows copying prod truly isolated?
23. Does an old Kafka DLQ require separate retention and cleanup?
24. Can an incident ticket containing a raw file become a new copy?
25. When a recipient processor has only acknowledged receiving a delete request, may all copies be reported verified?
26. Must the current deletion ledger be applied before serving a restore?
27. Should guards be tested with synthetic resources instead of copying real data?
28. Is a claim of "0 prod copies" trustworthy if local notebooks are uninventoried?
29. Is measuring business test utility necessary to avoid pressure to bypass policy?
30. Is completing Markdown/readback equivalent to academic Content QA?

**Answers:** Questions 1, 3–5, 8, 12, 13, 15, 16, 18, 20–22, 25, 28, and 30 are **no**. Questions 2, 6, 7, 9–11, 14, 17, 19, 23, 24, 26, 27, and 29 are **yes**.

Explain answers based on **origin/provenance, purpose, trust boundary, access, data categories, copies, retention, and evidence** rather than merely "production/test" in an environment name.

## Quick glossary

| Term | Meaning in this lesson |
| --- | --- |
| **Production copy** | Creating a data copy or representation from production to a new location/recipient |
| **Default deny** | Disallowing transfers unless a valid decision/scope exists |
| **Production-derived** | Data derived from production, potentially still linkable |
| **Synthetic fixture** | Fake data for testing, with provenance |
| **Pseudonymization** | Replacing direct identity with a reference/token that remains linkable |
| **Anonymization** | Process making data no longer practically identifiable within the evaluated scope |
| **Re-identification** | Recovering or inferring the subject from remaining signals |
| **Copy manifest** | Inventory of targets/versions/recipients requiring management |
| **DR restore gate** | Re-verifying policies/deletions/permissions before serving after restore |
| **Tombstone** | Deletion/revocation marker preventing stale replay |
| **Scoped evidence** | Evidence with explicit scope, authority, timestamp, and boundaries |
| **Processor acknowledgment** | Recipient confirmation; must distinguish RECEIVED from COMPLETED |

## Takeaways

**Production copy prohibition is the default rule against taking real data out of production merely for development, testing, or experimentation.** Any dump, snapshot, CDC event, object file, log, notebook, AI dataset, screenshot, or backup can contain PII, secrets, or signals linkable to individuals; **calling it staging/test, taking only a few rows, hashing emails, masking one column, or encrypting a copy does not automatically grant processing authority**. Prefer **deterministic synthetic fixtures, contract tests, generated performance data, safe mocks, and restricted production diagnostics on a need-to-know basis**. Block prod→dev/test paths across **IAM, database exports/snapshots, networks, secrets, object storage, brokers, CI/CD, and SaaS egress**; protect logs, retries/DLQs, notebooks, backups, and restored copies as well. When a genuine exception need exists and policy permits, require **purpose, data owner/privacy/security review, field/row/time minimization, isolated location, strict actor/recipient permissions, expiry, retention, lineage, and cleanup verification**; approval opens only one controlled path, never full-system cloning. When unauthorized copies are discovered, **halt new generation, restrict access, inventory all derived targets, handle hold/deletion/processor constraints properly, and honestly report `VERIFIED/PENDING/UNKNOWN`**. A restore must apply the current deletion/classification ledger before serving to prevent resurrecting deleted data. The ultimate goal is for **dev/test to have sufficient fake data to verify functionality and performance, without expanding purpose or creating extra production data copies outside authorized scope**.
