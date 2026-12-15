# Local developer data

## 1. What is local developer data and why must it be controlled?

**Local developer data** encompasses all data that a developer or development tool may **store, download, copy, extract, query, derive, or inadvertently record** on a personal computer/corporate device and the development environment attached to that device. The scope goes beyond source code and test datasets. It also includes **database dumps, container volumes, uploaded files, object storage emulators, caches, search indexes, IDE metadata, clipboards, shell history, debug logs, crash dumps, screenshots, packet captures, support documents, AI prompts, generated fixtures, and local backups**.

A risky practice is downloading an entire production database to a laptop just because a bug occurs on a single order. Even when a developer holds system operations privileges, that does not mean all customer data in the dump is **necessary or permitted to be brought to a local machine**. The dump can propagate into Docker volumes, console logs, Git staging, IDE history, cloud synchronization, or an AI tool. Deleting the original SQL file after debugging does not prove those copies have disappeared.

The lesson **“Local developer data”** belongs to the **Development and testing** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing **data classification and minimization** policies—from inventory, sensitivity labeling, defining processing purposes and sharing scope to **masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data throughout the full lifecycle**. In the developer environment, those principles apply to **daily engineering work**: reproducing bugs, running integration tests, creating fixtures, debugging, preparing demos, and sharing logs.

**Foundational principle:** **Do not bring production/raw personal data to local machines merely for debugging convenience.** Define beforehand the **purpose, required data types, synthetic or sanitized approach, device/user scope, outbound transfer paths, retention deadline, and cleanup verification method**. A device with full-disk encryption still requires these controls, because encryption does not automatically erase copies that have already been validly read.

### Learning outcomes

After this lesson, learners will be able to:

1. Build an **inventory of local data surfaces** including files, DBs, volumes, logs, IDEs, browsers, build tools, AI tools, and sync.
2. Classify **sources, copies, derived data, credentials, test fixtures, and diagnostic artifacts** by category/label.
3. Choose **synthetic, deterministic generated, masked, tokenized, or restricted subsets** appropriate for the testing purpose.
4. Explain why **hashing, pseudonymization, data masking, encryption, and fake-looking values** do not automatically produce anonymous data.
5. Design an approved **production-to-test boundary** that exports only sufficient fields/records with an expiration limit.
6. Configure **Spring Boot, Docker Compose, Testcontainers, local DB, IDE, CLI, logs, and CI** workflows toward minimal data.
7. Manage **secrets, OAuth tokens, certificates, cloud credentials, shell history, and debug payloads**.
8. Apply policies for **device posture, local access, container isolation, at-rest encryption, egress, and cloud synchronization**.
9. Distinguish **legitimate test data scenarios** from restricted production evidence exceptions.
10. Design evidence-backed **retention, cleanup, deletion, offboarding, backup restore, and incident response**.
11. Author **policy YAML, pseudocode, Java/Spring examples, and negative/positive test matrices**.
12. Measure **local data minimization coverage**, residual risk, and impact on development velocity.

## 2. Local does not mean safe or “unshared”

The word “local” easily creates the impression that data never leaves the device. Yet a workspace can be synced, indexed, backed up, or analyzed by many applications without the developer directly triggering it.

| Action | Copies that may appear | Risk |
| --- | --- | --- |
| Download production CSV | Downloads, browser cache, antivirus scan cache | PII exposure or lack of retention |
| Import into local database | Data directory, WAL/binlog, snapshots, temp | Deleting the CSV still leaves a DB copy |
| Run Docker Compose | Named volumes, image layers if copied by mistake | Persistence after stopping containers |
| Debug with IDE | Watch expressions, local history, session state | Raw objects containing sensitive data |
| Copy error into terminal | Scrollback, shell history, process argv | Credentials and SQL params exposed |
| Take a screenshot | Screenshots, thumbnails, sync folder | Customer data disseminated |
| Send logs to ticket/chat | Attachments, notifications, search index | Multiple users/recipients gain access |
| Ask AI to solve an error | Prompts, attachments, tool context, provider logs | Additional processor and retention |
| Run tests | Snapshots, reports, generated files | Raw fixtures end up inside artifacts |
| Commit a sample | Git objects/history, forks/remotes | Hard to retract all copies |
| Use cloud backup/sync | Vendor copies, version history | Exceeds approved region/purpose |
| Stop app or container | DB/logs/volumes remain | False belief that data was deleted |

### 2.1. Local is just one zone in data lineage

A common path is: **production system → approved extract → laptop download → local DB → generated report → IDE/log → ticket/AI → cloud copies**. Each arrow creates a **processing purpose and recipient boundary** that requires review. Controls must not stop at the initial download.

### 2.2. A corporate laptop is still a high-risk endpoint

Endpoint encryption, EDR, and MDM reduce risk, but do not turn a laptop into an **unrestricted production data store**. Assess **who can log in, local admin privileges, backup/remote support access, device loss likelihood, and software vulnerabilities**.

### 2.3. Developer experience and data protection matter equally

A policy that merely blocks all testing does not build better systems; teams may resort to using real data outside official workflows. Teams need **synthetic datasets realistic enough in structure, edge cases, and volume**, alongside a **restricted debugging path** when synthetic sources cannot reproduce a defect.

## 3. Classification model for data on developer machines

An illustrative taxonomy includes **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**, but must combine **data category, source, purpose, and linkability**. This is not a universal regulatory table for every organization; actual levels are determined by data owners and security/privacy/records teams.

| Local asset | Reference label/category | Conditions of use |
| --- | --- | --- |
| Newly generated synthetic user | INTERNAL/synthetic_fixture | No linkage to real individuals |
| Public documentation | PUBLIC/published_content | Watch license and examples |
| Sample source code | INTERNAL/source_code | No embedded secrets |
| Generated fake orders | INTERNAL/synthetic_business_data | Fake data with realistic constraints |
| Approved sanitized ticket | Potentially CONFIDENTIAL/derived_sensitive | Must assess re-identification risk |
| Production customer dump | CONFIDENTIAL/personal_contact and mixed | Do not bring local by default |
| Identity document/OCR | RESTRICTED/identity_document | Dedicated restricted case workflow |
| API key/refresh token/private key | RESTRICTED/authentication_secret | Secret manager and scoped identity |
| Real support screenshot | Potentially CONFIDENTIAL/derived_sensitive | Crop/redact per purpose |
| SQL explain plan | INTERNAL; may contain literals | Review before sharing |
| Heap/core dump | UNKNOWN or RESTRICTED | May contain both data and secrets |
| Source data hashed identifiers | Potentially CONFIDENTIAL/linkable | Hashing does not auto-anonymize |
| Browser session storage | Mixed credentials/personal_data | Do not export profiles/browser state |
| Test logs/CI artifacts | Per actual content | Safe logging and retention |
| External AI prompt trace | Per submitted data | Recipient and provider controls |
| Unknown archive/password-protected file | UNKNOWN/UNSCANNABLE | Do not default to clean |

### 3.1. Label by content and copies

If a copy of `identity_scan` is renamed to **sample.jpg**, it still contains identifying information and requires the corresponding protection level. If it is cropped/redacted to keep only a **fake layout shape** while metadata/linkability remains, one must re-evaluate **what data can actually be inferred**, rather than downgrading the label automatically.

### 3.2. Derived outputs inherit risk while linkable

A JSON payload with email removed that retains `student_id`, `rare_diagnosis`, and granular timestamps can still be linked to an individual. Logs, search vectors, embeddings, model summaries, and query outputs require **separate category evaluation**—never mark them PUBLIC simply because they were “transformed.”

### 3.3. UNKNOWN must not be treated as low sensitivity

An uninspectable binary file, or a dataset lacking provenance, must undergo **quarantine/review** according to risk level. Do not import UNKNOWN directly into a developer notebook merely because no customer name is visible.

## 4. Threat model: risks of local developer data

| Threat | Scenario | Priority control |
| --- | --- | --- |
| Lost/stolen laptop | Machine holds production customer dump | Do not retain raw; device encryption/management |
| Malware/remote access | Container/service exploited | Least privilege, patching, isolation |
| Overprivileged cloud credential | Laptop holds prod admin key | Ephemeral scoped credentials, no static secrets |
| Accidental git commit | Fixture contains real email/token | Pre-commit + remote checks + incident plan |
| Local backup/sync | Dump placed in personal cloud drive | Approved sync paths, exclude/quarantine |
| IDE extension | Extension reads workspace and snippets | Approved extensions, access review |
| AI assistant ingestion | Raw ticket/log sent to provider | Prompt minimization + approved model route |
| Terminal/process history | Command contains password/token | stdin/secret manager, no literal secret args |
| Docker volume residue | Database persists after container down | Inventory + secure lifecycle and teardown |
| Debug/trace logging | Full request/response body | Metadata-only logging |
| Cross-project leakage | Shared dev DB/volume/cache | Per-project isolation, no shared mixed data |
| Temporary files | Extracted CSV in /tmp | Ephemeral scoped storage and cleanup |
| USB/external storage | Copying evidence to take home | Block/review removable media |
| Screenshare/recording | Production record on screen | Synthetic demo, crop/redact, protected meetings |
| Support ticket attachment | Raw SQL rows attached to issue tracker | Safe diagnostic template + restricted evidence |
| Vendor tools | SaaS formatter/JSON viewer uploads raw docs | Processor approval; use local safe tools |
| Test-data poisoning | External sample contains instructions/secret | Fixture provenance and validation |
| Re-identification | Masked dataset remains linkable | Re-identification testing |
| Retention drift | Debug dump lives for months | Ownership, expiration and measured cleanup |
| DR restore | Backup resurrects deleted local files | Backup scope + reapply disposition |

### 4.1. Attackers do not need access to the production database

If a developer laptop stores a full dump, an attacker can extract data **through an endpoint weaker than the production DB**. Local copies expand the attack surface and break the assumption that PII resides solely in the production vault.

### 4.2. Authorized insiders can still accidentally share improperly

A developer with production operational access does not automatically have authority to **upload ID document photos to a bug tracker or let an AI tool read an entire repo**. Define the **current task, owner, environment, recipient, and retention** for each activity.

### 4.3. Do not rely on a single detector

Secret scanners, endpoint DLP, and antivirus have different coverage. Compressed/encrypted files, screenshots, or free-text JSON may slip through. **Zero findings does not mean data is safe**; apply **source minimization, environment separation, and access controls** first.

## 5. Inventory: where does data actually reside on the machine?

To clean data properly, you need a **local copy map**. A developer running **one database in Docker** can simultaneously create several hidden copies without realizing it.

| Surface | Examples | Inventory questions |
| --- | --- | --- |
| Workspace/repository | fixtures, .env, scripts, screenshots | Is there raw PII/secret? |
| Downloads/Desktop | CSV, ZIP, log, PDF | Who downloaded it, why, when does it expire? |
| Home/project temp | extracted files, tmp, spool | Does cleanup run? |
| Local databases | PostgreSQL/MySQL/SQLite/Redis | Data source, tenant, lifecycle? |
| Docker/Podman | volumes, bind mounts, build layers | Does stopping container delete bytes? |
| Kubernetes dev | PVC, port-forward, logs | Connected to prod or synthetic? |
| IDE | local history, debugger watches, plugins | Does it store real data objects/sessions? |
| Terminal | history, scrollback, profile scripts | Are there sensitive tokens/SQL literals? |
| Browser | downloads, devtools, localStorage | Are there session/customer payloads? |
| Build/test | reports, snapshots, test-results | Do CI/laptop artifacts contain PII? |
| Git | working tree, staging, object history | Were raw values committed or packed? |
| Clipboard/screenshots | copy buffers, screenshot apps | Is auto history/sync enabled? |
| API tooling | Postman/Insomnia collections, environments | Are there raw tokens/response examples? |
| Monitoring | APM agents, profilers, heap dumps | Are request bodies captured? |
| Local AI | chat transcripts, embeddings, vector stores | Are there retained prompts/docs? |
| Cloud sync/backup | OneDrive/Drive/Dropbox/vendor backup | Has data left the machine? |
| External storage | USB, disks, NAS | Encryption, ownership, deletion? |

### 5.1. Inventory by copies, not just filenames

A local database can have **main data files, WAL, backup dumps, checkpoints/snapshots, Docker volumes, and image artifacts**. Writing only “postgres-test” in the inventory is insufficient to guarantee cleanup.

### 5.2. Do not arbitrarily scan entire disks into monitoring systems

Inventory must comply with **corporate policy, employee privacy, legal basis, and device ownership**. Use **approved endpoint controls, managed workspace boundaries, and safe metadata**; avoid collecting an entire personal home directory without proper authority.

### 5.3. Useful inventory fields

An entry may record **safe asset ref, device/owner ref, data origin, label/category, purpose, project, location class, encryption status, authorized recipients, created_at, expires_at, hold ref, disposal status, and verification result**. There is no need to copy raw customer identifiers to govern copies.

## 6. Test data priority order: avoid production first

Not every test needs real data. Build a **tiered selection order** and escalate to a more sensitive tier only when less sensitive options cannot reproduce an identified bug.

| Tier | Data | Suitable use cases | Key caveats |
| --- | --- | --- | --- |
| 1 | **Synthetic generated** | Unit/integration, demo, API tests | Distribution/edge-case realism |
| 2 | **Deterministic seeded fixtures** | Reproducibility, regression | No real identifiers/secrets |
| 3 | **Approved statistical/shape synthetic** | Performance/load tests | Do not memorize or expose rare records |
| 4 | **Sanitized/minimized subset** | Certain data-specific bugs | Re-identification/derivative review |
| 5 | **Restricted in-place debugging** | Bugs impossible to reproduce synthetically | Do not pull raw local; scoped access |
| 6 | **Exception controlled export** | Cases genuinely needing a very narrow copy | Owner approval, device/recipient, TTL, evidence |

### 6.1. Synthetic first

Valid synthetic data can include **field names, constraints, foreign keys, null distributions, timezones, Unicode, fake duplicate IDs, and malformed file patterns**, while values do not link to real individuals. If the goal is UI testing, **real names, real photos, or real phone numbers are unnecessary**.

### 6.2. Do not mix real rows into fake datasets

A fixture with 99% fake rows and 1% real production profiles still contains real data. Enforce **provenance and the rule “all data must be synthetic unless approved”**; never label an entire dataset synthetic just because most rows look fake.

### 6.3. Why fake data is sometimes insufficient

Bugs can depend on **Unicode normalization, malformed legacy encoding, transaction concurrency, precision, collation, query planner distribution, unusual JSON nesting, or old schema history**. You can build a **synthetic reproduction based on approved structure** instead of copying real person records.

### 6.4. Quality synthetic data saves time

A test fixture suite with **versioned seeds, reproducible failures, stable fake IDs, and declared distributions** makes CI consistent and cuts the overhead of copying/transferring data and justifying production access.

## 7. Synthetic data: designing to cover edge cases

A good fixture must achieve **engineering diversity** without borrowing real personal information.

### 7.1. Cases to include

- Fake names with **Vietnamese Unicode, combining diacritics, whitespace, emoji, and long strings**.
- Emails under **example-reserved domains**, never real addresses.
- Phone-like strings **clearly synthetic/non-routable for real contact** per safe conventions.
- Timestamps in **UTC, other time zones, leap days, and DST** where domain-relevant.
- Null, empty string, missing property, and unknown enum.
- Orders across multiple **fake tenants with identical resource IDs** to catch IDOR.
- Records with **ACTIVE, SOFT_DELETED, RESTRICTED, HELD** states per synthetic ledger.
- Structured/nested JSON, malformed CSV/PDF, small ZIPs with fake files.
- Data with **fake quasi-identifiers** to test masking/linkability.
- Data volumes and skew to test performance/indexing.
- Retry/out-of-order events, duplicate message IDs, stale cache.
- Synthetic secret-shaped strings to test DLP scanners **without using valid credentials**.

### 7.2. Reproducible seed

~~~python
# Python illustration using standard library; generates fake data only,
# reads no production data, writes nothing outside the project.
import random

randomizer = random.Random(20261130)

STATUSES = ("CREATED", "PROCESSING", "CANCELLED", "COMPLETED")
TENANTS = ("tenant-alpha-test", "tenant-beta-test")

def make_fake_order(index: int) -> dict:
    tenant = TENANTS[index % len(TENANTS)]
    return {
        "order_ref": f"synthetic-order-{index:05d}",
        "tenant_ref": tenant,
        "status": randomizer.choice(STATUSES),
        "item_count": randomizer.randint(1, 5),
        "is_synthetic": True
    }

orders = [make_fake_order(n) for n in range(200)]
assert all(row["is_synthetic"] for row in orders)
~~~

This is an **illustrative fixture generator** to demonstrate seeds and markers, not a replacement for specialized test-data libraries. For more production-like structures, verify **schema constraints, referential integrity, business states, ownership, and licenses**, while ensuring no code path falls back to reading production.

### 7.3. Public seeds are not secrets

Seeds enable data reproducibility, but must never be used as **cryptographic keys or production randomness sources**. If encryption/tokenization must be tested, generate **ephemeral test-only keys**—never copy production keys and never allow test keys access to real data.

### 7.4. Do not use AI models trained on raw customers to “generate synthetic” data unreviewed

A generator trained on real data can **memorize or reconstruct rare rows**, especially on small datasets. Assess **training data usage, differential privacy/synthesis risk, membership/re-identification risk, provider, and retention**—do not treat synthetic output as exempt from review.

## 8. Masking and de-identification: conditions for use

**Masking** obscures/replaces values; **pseudonymization** replaces identifiers with linkable substitutes; **anonymization** requires evaluating re-identification capability in a specific context. The three concepts are not identical.

| Treatment | Example | Limitations |
| --- | --- | --- |
| Remove field | Drop `identity_document` | Some tasks cannot test layout |
| Generalize | Age into age bands | Rare combinations remain linkable |
| Redact | Phone to mask characters | Format/relationships may be lost |
| Deterministic token | Customer ID → opaque per dataset | Linkability and mapping store |
| Shuffle | Swap emails across rows | Relationships/inference may remain |
| Random replacement | Generate fake names/emails | Easily breaks consistency across joins |
| Hash | SHA-256(email) | Low entropy, dictionary attacks |
| HMAC keyed pseudonym | HMAC(email, secret key) | Still linkable; key custody |
| Synthetic generation | New data without copying raw rows | May miss rare corner cases |
| Aggregation | Counts/buckets | Small-group/differencing risk |
| Encryption | Protects bytes under a key | Not anonymization |

### 8.1. Masking outside production may already be too late

A pipeline that pulls a **full production DB dump locally and masks afterward** has already placed raw data on the laptop. Better: **mask/project inside a privileged processing zone** before export; only the verified dataset crosses the boundary.

### 8.2. Consistency and uniqueness

If a customer appears across multiple tables, independent randomization can cause **broken FKs, false data quality, and test failures**. Use **controlled deterministic mapping per dataset/case**, manage mappings/keys in a trusted environment, and evaluate linkability. Never ship the original mapping table alongside the sanitized dataset to a developer's machine.

### 8.3. Free text is hard to guarantee

A `support_notes` field may contain names, medical conditions, passwords, access tokens, or embedded scan images in HTML. Simple regex masking can miss **natural language, encodings, PDF OCR, or nested content**. By default, **drop the field or use synthetic notes**, unless a specialized content-inspection pipeline and approval exist.

### 8.4. Processed data must still be properly labeled

A tokenized subset may still be CONFIDENTIAL if it links to a subject/record. Never set `classification=PUBLIC` simply because the email field became a hash. Downgrading a label requires **owner evidence, a privacy risk assessment, and consent/purpose compatibility** where applicable.

## 9. Production → local boundary: verify authority before export

A **production-to-dev copy pipeline** transfers data to an environment typically with weaker protections; it must be engineered as a **controlled data export**, not an ad hoc operation by anyone holding DB credentials.

### 9.1. Seven requirements for a controlled export

1. **Purpose:** specific bug/task, owner, and expected output.
2. **Necessity:** why synthetic/in-place debugging is insufficient.
3. **Scope:** exact record classes, rows, fields, time window, and tenant.
4. **Transformation:** server-side minimization/masking/synthesis with verified output.
5. **Recipient:** approved device/workspace, developer identity, region, and tools.
6. **Time:** expiration/cleanup deadline, hold constraints, and rollback.
7. **Evidence:** approval, extraction version, verification checks, and copy registry.

### 9.2. Project columns before export

~~~sql
-- Illustration: read only the fields needed to reproduce delivery state.
-- Parameters must be verified through an authorized workflow; no arbitrary pulls.
SELECT
    order_ref,
    delivery_status,
    delivery_eta_window,
    retry_count
FROM shipment_processing
WHERE tenant_id = :approved_tenant_ref
  AND order_ref = :approved_order_ref
  AND deleted_at IS NULL;
~~~

Even with a scoped query, **safe refs can be linkable**; if they can be converted to synthetic IDs in the source zone, do so. A query alone does not prove developer authorization: enforce **actor/task/record-level authorization** and check retention/holds.

### 9.3. Do not land raw copies in staging to await sanitization

A sound pipeline is **source restricted query → transform/validate in controlled processing domain → approved minimized artifact → encrypted scoped transfer → managed local workspace**. A staging bucket storing raw data while waiting for a dev to run a script is **a new high-risk storage location**.

### 9.4. Fail closed on unknowns or validation failures

If a classifier cannot inspect a PDF, an unknown JSON key appears, a dataset contains a real credential, or a transform lacks mandatory field masking, **halt the export**. Record a **safe reason code and review**; never use detector failure as an excuse to bypass.

## 10. Local databases: PostgreSQL, MySQL, SQLite, Redis, and emulators

Local DBs can help reproduce bugs but create many hard-to-spot copies: **data directories, WAL/binlog, indexes, snapshots, temporary tables, dumps, and persistent volumes**.

### 10.1. Separate DBs by project and purpose

- Use a **project-specific synthetic database** with a clear name and owner.
- Do not reuse the same local DB across projects if categories/scopes differ.
- Avoid a shared admin account with a production password.
- Use **test-only roles** and restrict network binding to loopback or approved container networks.
- Enable **at-rest encryption** per device/volume policy; protect backups if any.
- Do not expose a DB port publicly on `0.0.0.0` without justification and firewalling.
- Check **connection strings in logs, `.env`, shell history, and service discovery**.
- Regularly reset from synthetic seeds rather than keeping test state indefinitely.

### 10.2. Database fixtures should include multiple fake tenants

With only one tenant, tests can miss **cross-tenant JOINs, RLS session context leakage, and IDOR**. Create **two synthetic tenants**, records with overlapping safe refs where the system allows, revoked actors, and deleted states. No real customer is needed to find these logic bugs.

### 10.3. Redis/caches are data stores too

A local Redis instance may hold **session tokens, serialized entities, OTP test fixtures, and request bodies**; seeing no file on the Desktop does not mean data is gone. Manage **TTL, volumes/snapshots, auth, key patterns, port exposure, and cleanup**. Never store production tokens for integration testing.

### 10.4. SQLite inside the project directory

A `.db` file can easily be committed or synced by mistake. Combine **`.gitignore` + artifact scanning + approved ephemeral test directories**, alongside a guard **blocking production fixtures**; `.gitignore` only prevents adding by default and does not remove already tracked files.

## 11. Docker/Podman volumes, layers, and local Kubernetes

Container lifecycle does not equal data lifecycle. After a container is stopped or removed, **named volumes, bind mounts, build layers, registry images, or logs** may still retain raw data.

### 11.1. Where copies can persist

| Component | Risk |
| --- | --- |
| Named volume | Survives container removal |
| Bind mount | Writes into workspace/home directory |
| Docker image layer | Accidentally `COPY`ing a dump or `.env` into an image |
| Docker build cache | Raw artifacts may be retained |
| Container logs | SQL parameters, HTTP bodies, stack traces |
| Local registry | Image containing fixtures/secrets |
| Compose override | Mounting a sensitive directory by mistake |
| Kubernetes PVC | Data persists after pod deletion |
| Port-forward/tunnel | Accidentally exposing prod DB to local tools |
| Temporary containers | Uncleaned snapshots/export volumes |

### 11.2. Docker Compose example for synthetic data

~~~yaml
# Local development example only, with test-only credentials.
# Sample password must never be used in production or shared environments.
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: sample_dev
      POSTGRES_USER: sample_dev_user
      POSTGRES_PASSWORD: local_example_only
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - sample_dev_db:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U sample_dev_user -d sample_dev"]
      interval: 3s
      timeout: 2s
      retries: 10

volumes:
  sample_dev_db:
~~~

This is an **illustrative** configuration. The named volume persists until cleaned per procedure; the DB account and password written in the Compose file are **test-only** and must not be used when real secrets are needed. Image versions must be pinned/reviewed per project policy—do not treat this example as patching/security-update guidance. When connecting from another container instead of the host, apply an appropriate network policy.

### 11.3. Stopping is not deleting

Standard **`docker compose down`** may retain volumes; depending on options, volumes and external storage behave differently. **Never run blanket deletion commands on a user's machine**; cleanup must verify the exact project/volume, backup dependencies, owner, and execution authority. Use an idempotent script that lists **resources slated for cleanup and verifies scope** prior to deletion.

### 11.4. Keep build secrets out of image layers

Never **`COPY .env`, `service-account.json`, or `customer.csv`** into an image, and never echo credentials in Dockerfile `RUN`/build logs. Use **platform build-time secret facilities and ephemeral credentials**, and inspect image layers/caches and SBOM/artifacts where appropriate. Secrets committed or baked into layers require **revoke/rotate + copy cleanup**, not just renaming the file.

## 12. Testcontainers and integration tests: isolating fake data

**Testcontainers** runs dependencies in containers for integration testing; it **does not automatically ensure data minimization**. If tests seed from a raw production dump, the container still processes raw PII and can leave traces in volumes/logs.

### 12.1. Usage principles

- Seed from **synthetic SQL/scripts** in test resources.
- Separate **test schemas, ephemeral containers, and volumes** by lifecycle.
- Do not mount a **home directory containing production exports** into a container.
- Do not use **production DB credentials** in test configs.
- Configure **test logs** not to record request bodies/cookies/tokens.
- Check **Ryuk/cleanup semantics per runtime and CI environment**; do not assume all containers/volumes vanish on crash.
- Test **rollbacks, malformed inputs, timeouts, two tenants, and deleted records** using fake data.
- If artifacts must be kept for CI debugging, limit to **safe logs and synthetic snapshots** with a TTL.
- Use **resource labels/IDs** to clean only the right test containers without deleting other projects' containers.

### 12.2. Illustrative Spring Boot integration test

~~~java
// Spring Boot + JUnit 5 + Testcontainers example; versions/dependencies
// and test configuration must be verified by the project before running.
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Assertions;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OrderRepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("synthetic_test")
            .withUsername("synthetic_user")
            .withPassword("test_only_password");

    @Test
    void testContainerUsesOnlySyntheticDatabase() {
        Assertions.assertEquals("synthetic_test", postgres.getDatabaseName());
        Assertions.assertTrue(postgres.isRunning());
        // A real integration test must wire the datasource to the container,
        // seed synthetic fixtures, then assert tenant/field projections.
        // Never use a production datasource or auto-import a real SQL dump.
    }
}
~~~

This example only illustrates **container initialization and a guard on the database name**; the test above does not verify repository logic or data-classification policy. When wiring real Spring Boot tests, use a version-compatible **`DynamicPropertySource` or `ServiceConnection`**, and verify the active profile/test datasource cannot fall back to production.

### 12.3. Guard tests against connecting to production

A profile misconfiguration can make an integration test connect to **production/staging containing real PII**. Place guards on **environment identification, allowed DB hosts/accounts, database name prefixes, credential origin**, and CI network policy; do not rely solely on `spring.profiles.active=test` if the datasource can be overridden.

## 13. IDE, debugger, editor history, and extensions

IDEs can generate copies smaller than test files yet even more sensitive: **watch expressions, memory snapshots, run configurations, local history, auto-saved buffers, editor caches, and extension telemetry**.

### 13.1. Debugger and object inspection

A breakpoint on a `CustomerEntity` object can reveal **full name, email, payment token, and password hash** in the variables pane. When sharing screenshots or recordings, that data can leak outward. Use **synthetic records** or specialized restricted debugging, and crop/redact unnecessary values.

### 13.2. IDE run configurations

Run configs may contain `-Dpassword=...`, `AWS_SECRET_ACCESS_KEY`, or bearer tokens. Use **secret manager/runtime environment injection**, avoid storing raw secrets in repos or exported IDE settings, and inspect **IDE cloud sync, backups, and diagnostic uploads**.

### 13.3. Extensions and AI coding assistants

A plugin with workspace read access may collect **source snippets, untracked files, debug logs, output windows, and prompts** depending on permissions/settings. Inventory **approved extensions, permissions, exact account/tenant, provider retention/data-use settings, and folder exclusions**. Never assume “enabling privacy mode” guarantees zero logs/copies everywhere; require evidence and verify actual config.

### 13.4. Local history does not follow Git lifecycle

A developer removes a secret file from the Git working tree, yet IDE local history or OS snapshots may still keep it. During an incident, scoping must check **local copies and synced histories**; do not promise every byte is gone just because `git status` is clean.

## 14. Terminal, clipboard, screenshots, and browser

Many local data leaks stem not from code, but from **operational habits**.

### 14.1. Shell history and process arguments

A command like **`db-client --password=secret`** can appear in **shell history, process listings, and diagnostic logs**. Prefer **short-lived credentials from a secret manager, secure stdin/prompts, or scoped credential providers**, depending on the tool. Do not paste production API keys into chat or terminal for quick reuse.

### 14.2. Clipboard and clipboard managers

Copied tokens, SQL rows, customer IDs, or raw requests can persist in clipboard history/cloud sync. When moving sensitive data between tools, use an **approved secure workflow** with cleanup; do not treat Ctrl+C/Ctrl+V as a zero-retention channel.

### 14.3. Screenshots and recordings

A debug screenshot can expose **names, emails, phone numbers, order details, secrets, browser tabs, internal URLs, and notifications**. Prefer synthetic reproductions; when real evidence is strictly required, **crop/redact before leaving the restricted environment**, and check image metadata as well as destination/sharing retention.

### 14.4. Browser devtools and REST clients

HAR files, HTTP request histories, Postman/Insomnia collections, and browser profiles can contain **headers, cookies, access tokens, and response bodies**. Never upload production HARs to a general issue tracker, never sync environments with secrets to personal accounts, and never share browser profiles.

### 14.5. Even filenames and paths can leak

A file named `john-smith-case-123.json` embeds PII in the filename and can show up in SIEM, Git, tickets, or OS recent files. Use **safe opaque refs and file classes**, never real customer names in artifact names.

## 15. Git, repositories, commit history, and release artifacts

Git is often viewed as containing only source code, yet a committed **customer CSV, `.env` with credentials, HAR, screenshot, or SQL dump** can propagate into **repository history, forks, mirrors, CI workspaces, code search, release artifacts, and developer clones**.

### 15.1. `.gitignore` is necessary but insufficient

A file listed in `.gitignore` still sits on disk and can be read by IDEs, backups, or AI extensions. If a file was already tracked by Git, adding it to `.gitignore` **does not erase Git history**. Therefore combine:
- A repository skeleton **free of real secrets/PII**.
- **Commit hooks and server-side scanning** on staged files/history.
- CI policies checking **test fixture provenance**, file sizes/formats, and sensitive paths.
- A secret manager replacing literal tokens in source.
- PR reviews with **classification awareness**, without pasting raw issue evidence.
- On credential exposure: **revoke/rotate**, not merely history rewrite.
- On personal data exposure: **contain, engage owner/incident response, build copy inventory, and execute retention/disposition**, never assuming all clones/forks deleted it.

### 15.2. Generated files can also be committed

OpenAPI samples, test snapshots, Markdown fixtures, DB migrations, `.http` client files, and benchmark outputs often receive cursory review. Ensure **generated examples are all synthetic/approved**—never run an export script from production to “fill in realistic examples.”

### 15.3. Git LFS and artifact stores are separate storage locations

Large data in Git LFS or package/release artifacts can remain in remote caches, mirrors, and backups. Never treat **`git rm`** as a completed deletion request. Verify provider-specific retention/garbage collection and off-repo copies where authorized.

### 15.4. Leakage flow diagram

~~~mermaid
flowchart TD
    RAW[Raw customer data wrongly copied local] --> FILE[Fixture / dump / screenshot]
    FILE --> GIT[Git index and commit objects]
    GIT --> REMOTE[Git remote, fork, mirrors]
    GIT --> CI[CI clones and test artifacts]
    FILE --> IDE[IDE local history and extensions]
    FILE --> SYNC[Cloud sync / endpoint backup]
    FILE --> AI[AI coding assistant context]
    REMOTE --> RECIPIENT[Unknown recipients and cached copies]
    CI --> RECIPIENT
    SYNC --> RECIPIENT
    AI --> RECIPIENT
    STOP[Revoke, restrict, assess and disposition] --> FILE
    STOP --> REMOTE
    STOP --> CI
    STOP --> IDE
    STOP --> SYNC
    STOP --> AI
~~~

## 16. Secrets and credential hygiene on developer machines

A credential can grant access to **production infrastructure, KMS, databases, SaaS, customer data, CI pipelines, and code repositories**. It differs from PII in that it may require **immediate revocation/rotation upon risk of exposure**.

### 16.1. Credential classification

| Credential | Example | Local development policy |
| --- | --- | --- |
| Database password | Production DB password | Never place in local fixtures/`.env` |
| API token | Token calling production CRM | Use short-lived scoped identity when permitted |
| OAuth refresh token | Allows renewing access | Never store in publicly synced Postman collections |
| SSH private key | Server/repository access | Key management with passphrase and scope |
| Cloud access key | Access to buckets/queues | Prefer federated/temporary credentials |
| TLS client certificate/key | Service authentication | Secure key store and expiry |
| KMS decrypt grant | Decrypting encrypted data | Do not grant to dev env unless required |
| Test-only secret | Fake credential, isolated locally | Never reuse between production and tests |
| Signing key | Webhook/JWT verification | Key versioning/rotation, never copy prod key |
| Recovery code/OTP | Account recovery | Never use real account fixtures |

### 16.2. Do not equate disk encryption with secret protection

Full-disk encryption helps when a device is lost while locked, yet software running under the developer's account can read plaintext once unlocked. Use **OS keychain/approved secret managers, ephemeral tokens, privilege separation, device posture, and access audits** to reduce risk if an application or extension is compromised.

### 16.3. `.env` is only for fake/non-sensitive data per policy

`.env` files are convenient, yet can enter **Git, backups, IDE indexing, diagnostics, and terminals**. Never copy production secrets into `.env` and rely on `.gitignore`. If a development secret still carries real access capability, it requires **security handling** proportional to scope; “dev” in a name does not make it harmless.

### 16.4. When a token enters Git/logs/AI

1. Determine whether the **token is currently valid** via a safe owner/issuer check.
2. **Contain** the dissemination path; avoid re-pasting the full secret to describe the incident.
3. **Revoke/rotate** via the secret owner and check application dependencies.
4. Inspect **usage/access logs and permissions** in scope.
5. Trace **Git history, clones, logs, tickets, AI prompts, and backups** as appropriate.
6. Record a **safe incident ref, category, status, and residual copies**—never the raw secret.
7. Close the case once **credential risk and copies within verifiable scope** are addressed.

## 17. Source code, logs, stack traces, and debugging telemetry

A debug statement like **`log.debug("request={}", object)`** can turn real test data into a persistent copy. Frameworks can also automatically log **JSON requests/responses, headers, bind parameters, SQL rows, exceptions, and bodies**.

### 17.1. Safe structured logging pattern

~~~java
// Illustrative SLF4J pattern; actor/orderRefs must be purpose-scoped safe refs.
final class DeliveryDiagnostic {
    private final org.slf4j.Logger log =
        org.slf4j.LoggerFactory.getLogger(DeliveryDiagnostic.class);

    void deliveryStatusRead(String safeTaskRef, String statusCode,
                            long durationMs, int rowCount) {
        log.info(
            "event={} task_ref={} status={} row_count={} duration_ms={}",
            "DELIVERY_STATUS_READ",
            safeTaskRef,
            statusCode,
            rowCount,
            durationMs
        );
    }

    // Anti-patterns to avoid:
    // log.debug("customer={}", fullCustomerEntity);
    // log.error("failed request body={}", rawRequestBody);
}
~~~

Even with safe refs, an identifier can still be **linkable** when a mapping exists; log retention/IAM must match. Do not log raw actor emails, session cookies, bearer tokens, or document contents for “query convenience.”

### 17.2. Spring Boot logging configuration

~~~yaml
# Illustrative development config: do not enable HTTP body or
# SQL bind-value logging to debug with unapproved data.
logging:
  level:
    root: INFO
    org.hibernate.SQL: WARN
    org.hibernate.orm.jdbc.bind: OFF
    org.springframework.web: INFO
    org.springframework.security: INFO

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Logger names and behaviors change across **framework/library versions**; YAML does not cover every datasource proxy, HTTP wiretap, JDBC driver, APM, or SDK. Test **synthetic data with markers** end-to-end across the pipeline to verify **no raw payload appears in logs/traces/exception reports**. Also verify Actuator endpoint access and effective profiles.

### 17.3. SQL logging and query params

Use **parameter binding** to prevent SQL injection, yet a logger may still record bind values. When evaluating query performance, use **safe SQL fingerprints, operation codes, row counts, and latency**—never dump literal parameters or full rows.

### 17.4. Crash/core/heap dumps

A heap dump captures a memory snapshot that can hold **PII, tokens, raw request bodies, credentials, and decrypted data**. It must be **classified for potential real data**, with an owner, restricted storage, transfer approval, TTL, and deletion verification. Never upload a production heap dump to an unapproved SaaS profiling tool.

### 17.5. Do not generate raw error reports in place of responses

An integration test exception should not write a file containing the entire JSON request for QA lookup. Use **safe error codes, synthetic reproduction seeds, schema paths, safe request refs, and policy versions**; if raw evidence is truly needed, keep it in a restricted workflow.

## 18. Device posture, identity, and local access control

Local data policy must be enforced across **device, user, account, and workspace**. Do not treat an INTERNAL label as an open license for every laptop.

### 18.1. Device security baseline

- **Organizationally managed devices** whenever accessing higher-risk data.
- **OS/security patches**, disk encryption, screen lock, malware/EDR controls.
- **Least-privilege user accounts**, avoiding always running IDEs/databases/containers as admin/root.
- **Approved remote access** and strong authentication for accounts.
- **Filesystem permissions** for protected workspaces/caches/exports.
- **Network firewalling** and binding local services only to required interfaces.
- **Approved backup/sync** aligned with sensitivity and business purpose.
- **Device inventory, lost-device runbook, and offboarding**.
- **Application/extension trust** and dependency updates.
- **Separation of personal/work profiles** where policy applies.

### 18.2. BYOD and non-managed devices

Do not assume production-derived data may be exported to BYOD just because “the user signed into the corporate VPN.” Enforce **explicit policy on device trust, encrypted workspaces, remote access, backups, family/shared accounts, admin access, and loss response**; if requirements are not met, use a **remote development/restricted environment**.

### 18.3. Local DB ports and network exposure

A PostgreSQL container published on **`0.0.0.0:5432`** may allow connections from other hosts on the network if firewall/routing permits. In learning examples, binding **`127.0.0.1`** narrows exposure, though it does not replace auth, TLS, or isolation. Across WSL2, VMs, Docker networks, port-forwarding, VPNs, and IPv6, verify **actual listener exposure** rather than inferring from one config line.

### 18.4. Shared workstations or pair programming

A shared environment requires **per-user accounts, access control, session cleanup, and synthetic demo data**. Do not open restricted records over screenshare or hand personal tokens to colleagues to “test for you.”

## 19. Network egress, remote development, and cloud tools

Local data can leave the machine through **package registries, telemetry, IDE sync, extension APIs, error reporting, Git hosting, cloud buckets, remote development, and AI inference**.

### 19.1. Egress inventory

| Egress path | What to check |
| --- | --- |
| Git remote | Repository ownership, file scanning, secret history |
| AI coding assistant | Data use, tenant/account, model provider, tool access |
| IDE extension | Permissions, telemetry/auto-upload, approved vendor |
| APM/crash reporting | Content capture settings, sampling, retention |
| JSON formatter/web utility | Does it upload payloads to a server? |
| SaaS issue tracker | Recipient scopes, attachments, expiration |
| Package/build service | Build logs, dependency scripts, artifact content |
| Cloud sync drive | Approved account, region, retention, personal account risk |
| Remote desktop/dev VM | Where storage actually resides, logs/backups |
| API testing tool | Collections/environments/cookies synced to cloud |
| Collaboration chat | Attachments, threads, search and previews |
| Vendor support upload | Contract, exact use case, file/field minimization |

### 19.2. Remote dev helps reduce local raw data, but is not automatically safe

A remote IDE accessed via browser/SSH can process data on a secure VM without copying it to a laptop. However, **terminal output, clipboard, screenshots, port forwarding, cached files, remote workspaces, and backups** can still create copies. Require **allowlisted workspaces, ephemeral accounts, session recording policy, no unnecessary raw downloads**, and verified deletion.

### 19.3. Do not block networks arbitrarily to “control data”

Egress restrictions must balance **purpose and operability**; approved package registries/tooling can be allowed, while **blocking raw customer dumps to unknown SaaS**. Proxy/TLS inspection carries privacy and technical limitations; evaluate jointly with Security/IT/Legal.

### 19.4. Telemetry metadata is not harmless by default

A trace containing **`user_id`, full path, request URL, or email** is linkable. Record only **approved low-cardinality event codes, latency, safe operation refs, and task categories**—never copy raw payloads into metric names or span attributes.

## 20. AI coding assistants, prompts, and data sent to models

A developer may paste an error into a chatbot or let an agent read a repo. This is **a recipient/data processing path** that can include source code, configs, logs, local files, terminal output, screenshots, and credentials.

### 20.1. Permitted data levels for AI

| Content | Risk | Handling |
| --- | --- | --- |
| Synthetic stack trace | Usually low if secret-free | Use safe example |
| Error code and schema path | Aids debugging | Omit raw PII |
| Redacted request structure | Useful for validation analysis | Check hidden identifiers |
| Full customer request body | Contains PII/secrets | Do not send broadly; restricted workflow |
| Local `.env` | Tokens/keys | Exclude; never paste |
| Production SQL result rows | Personal/financial | Query projection/synthetic |
| Real screenshot | Visible/hidden personal data | Synthetic or crop/redact first |
| Repo source code | May be confidential IP | Approved tenant/provider/tool policy |
| Incident evidence | Restricted data/hold | Dedicated approved environment if needed |
| Vector embedding/summary | Can be linkable | Classify and retain as derived data |

### 20.2. Prompt minimization

You do not need to paste an **entire `CustomerEntity`** to ask “why did validation fail?”. You can provide:
- Field name and JSON Schema shape;
- Safe error code + constraint;
- Synthetic example exhibiting the same violation;
- Minimal code snippet;
- Library/framework version (when relevant);
- Expected vs actual behavior **with no raw subjects**.

### 20.3. AI agents with file/tool access

If a tool can read the entire workspace, files excluded from Git can still enter prompts. Enforce **workspace boundaries, allowlisted files/tools, approval for side-effecting actions, no production credentials, and safe tool-result projection**. A prompt instruction saying “don't read secrets” does not replace real filesystem/tool authorization.

### 20.4. Use the exact approved provider

An AI brand may offer both **personal accounts and enterprise tenants** with different features and data retention; verify the **exact account/deployment, region, data use, logs, memory, approved processing purpose, and deletion controls**. Do not assume disabling model training means zero retention.

### 20.5. Do not use test fixtures containing PII to benchmark models

Evaluation prompt sets, embeddings, and fine-tuning datasets create **new copies and data uses**. Use **synthetic/approved de-identified data** or a restricted, authorized process. If real evidence is genuinely used, define **owner, scope, recipient, retention, consent/legal basis, and disposition**.

## 21. Cloud sync, backups, and local histories

Many managed machines run **automatic backups, cloud folder sync, snapshots, file versioning, and endpoint recovery**. When a developer deletes a temp folder, synced copies may persist.

### 21.1. Distinctions to maintain

| Action | What may happen | What not to conclude |
| --- | --- | --- |
| Delete file from workspace | File disappears from that path | All bytes/versions are erased |
| Empty recycle bin | Reduces copies via UI | Other backups/snapshots are gone |
| Docker volume removed | Named volume is gone | Image layers/host copies are erased |
| Git history rewritten | Some objects leave the branch | Remote clones/forks/backups are erased |
| Browser cache cleared | Some local content is cleared | Sync/provider logs are erased |
| Cloud sync delete | Syncs deletion state | Version history/backend retention is gone |
| DB table truncated | Current logical rows are empty | WAL, backups, snapshots are gone |
| Prompt chat deleted | Chat disappears from UI | Model provider copies/retention are definitely gone |

### 21.2. Backup policy by data type

For synthetic data, backing up or regenerating from seed is fine. For approved exception production-derived restricted data, ask **whether the backup agent copies it automatically, which server/region retains it, for how long, and what the restoration path is**. If copies cannot be protected and expired on time, the local device may **not be an authorized destination**.

### 21.3. Immutable backups and legal holds

Immutable/held backups protect integrity, yet do not grant blanket permission to retain every test dump indefinitely. Require policy on **record class, purpose, backup schedule, hold scope, and restore-time reapplication**; report exceptions/limitations when an individual copy cannot be deleted.

### 21.4. Restores must not resurrect deleted data

A backup restore can reintroduce **old customer fixtures/credentials, deleted records, and unsafe logs**. Restore into an **isolated environment**, apply the **current deletion/ACL/label/retention ledger**, and re-scan before opening the workspace or sharing with developers.

## 22. Retention and cleanup policy for local data

Local data should have an **owner, purpose, TTL/review date, and disposition path**. “Keeping it around just in case” is not a retention rationale.

### 22.1. Illustrative lifecycle matrix

| Type | Retention principle | Disposal |
| --- | --- | --- |
| Deterministic synthetic fixture | Lifetime of test/repo | Can regenerate from seed |
| Ephemeral test DB | Test session lifetime | Teardown and verify volumes |
| CI synthetic artifacts | Debug/repro needs | Automatic expiry |
| Sanitized support evidence | Approved incident purpose | Controlled cleanup and copies review |
| Restricted exception subset | Short, explicit expiry | Scoped verified disposition |
| Debug logs | Metadata-only; limited retention | Rotate/delete per policy |
| Crash/heap dump | Restricted, time-boxed review | Restricted erasure/approval |
| Temporary exports | Minimal transfer window | Cleanup with evidence |
| Backup snapshot | Per records/DR purpose | Approved backup expiry |
| Credential file | Do not store prod credentials | Revoke/rotate if exposed |
| AI prompt/cached context | Per approved provider/tenant policy | Deletion/expiry workflow |
| Local notebooks | Synthetic default | Reset workspace/outputs and artifacts |

Do not impose a fixed day count across every organization without **records/legal/operational review**. Labels alone do not decide retention; record class, purpose, lawful obligations, and holds determine actual retention periods.

### 22.2. Cleanup must know which assets are in scope

Never run commands that **wipe all temp/home/Docker volumes**, as they can destroy other projects or evidence that must be preserved. A good runbook identifies the **approved project root, exact volume/resource names, version, owner, hold/backup state, and operation ID**, then deletes strictly within scope with readback.

### 22.3. File deletion does not equal cryptographic erasure

SSD wear leveling, filesystem snapshots, journals, and backups can retain copies. **Secure erasure/cryptographic erasure** carries specific technical/key-domain prerequisites; never claim it solely from `rm` or emptying the recycle bin. On managed endpoints, coordinate with an **IT/security-approved sanitization process** and report evidence/limits.

### 22.4. Cleanup verification

Evidence can include **safe asset refs, expected paths, observed absence, volume/DB deprovision results, sync status, backup handling, deletion request ID, and residual risks**. Never store raw customer values inside cleanup reports as proof.

## 23. Distinguishing local test-data cleanup from data subject erasure rights

A user erasure/correction request can render a production-derived local dataset no longer compliant. Developers cannot claim “deleted from source” if **local debug copies, Git fixtures, CI artifacts, and AI caches** still retain it.

### 23.1. Delete/correction propagation

1. Receive the request from an **authorized privacy/lifecycle service**, never act on unverified chat messages.
2. Trace **source → approved exports → local workspaces → logs/caches → backups/sync → external processors** via inventory.
3. Determine **which copies require deletion, correction, restricted preservation, or exemption** based on purpose/legal hold.
4. Halt **normal access and redistributions** during processing.
5. Execute scoped cleanup, preserving **safe verification evidence**.
6. For external providers, distinguish **request sent, acknowledged, confirmed, and unknown**.
7. Apply the deletion ledger during **re-seed/replay/restore** to prevent resurrection.
8. Report **residual copies** honestly rather than stopping once the SQL file is gone.

### 23.2. Holds do not grant reuse rights

A restricted incident dataset retained as evidence must not become a general test fixture simply because it cannot be deleted. It must sit in a **restricted evidence workspace** with case-scoped access, review dates, and activity audits—never loaded arbitrarily into CI or AI tools.

### 23.3. Account/device offboarding

When a developer leaves a project, rotate/revoke credentials, transfer necessary ownership, inspect local copies/synced folders/VMs, and deprovision access. Do not demand that users **hand over entire personal drives**; follow managed corporate endpoint procedures with proper authority and privacy protections.

## 24. When production data is truly needed: restricted debugging workflow

Some bugs cannot be reproduced synthetically due to **data-dependent defects**: unusual encodings, rare history sequences, legacy documents, payment reconciliation, or event ordering. In those cases, prefer **in-place debugging inside a protected environment** before considering an approved subset copy.

### 24.1. Decision tree

~~~mermaid
flowchart TD
    BUG[Bug or test requirement] --> SYN{Synthetic reproduction possible?}
    SYN -->|Yes| FIX[Build deterministic synthetic fixture]
    SYN -->|No| MIN{Can inspect approved metadata or derived facts?}
    MIN -->|Yes| FACTS[Restricted query projection / safe diagnostics]
    MIN -->|No| REMOTE{In-place restricted debugging possible?}
    REMOTE -->|Yes| SECURE[Approved remote secure workspace; no raw local export]
    REMOTE -->|No| EXCEPTION[Request case-specific controlled local export approval]
    EXCEPTION --> APPROVED{Owner/Privacy/Security approval and safeguards?}
    APPROVED -->|No| STOP[Stop/revise debugging approach]
    APPROVED -->|Yes| TRANSFORM[Source-side minimization, data masking and validation]
    TRANSFORM --> DEVICE[Managed scoped workspace, no uncontrolled sync]
    DEVICE --> CLEAN[Expiry, cleanup, recipient and backup reconciliation]
~~~

### 24.2. Exception scope

An approval should specify **incident/task ref, exact records/fields, business necessity, device/workspace, developer principals, data categories, transformation, recipient/AI limitations, TTL, hold/deletion state, owner, approver, and cleanup verification**. There is no blanket approval for “all production dumps on the team's laptops for 6 months.”

### 24.3. Real data does not justify copying entire rows

If a bug stems from unusual Unicode in one field, craft a **synthetic string with matching normalization/encoding characteristics** or take a **reviewed minimal transformed snippet**. There is no need to extract full customer profiles, phone numbers, payments, or identity evidence to debug collation.

### 24.4. Do not place restricted evidence into CI/CD by default

If a restricted subset must be stored, keep it only in a **segregated encrypted environment** with approved IAM and egress; public/shared CI runners, build logs, artifact downloads, and general test fixtures are usually unsuitable. Write a **synthetic regression test once the root cause is understood**, then dispose of the restricted evidence.

### 24.5. Plan the ending from the start

Never release a data extract without knowing **who owns cleanup, what event terminates it, which copies may arise, and how verification will be measured**. Cleanup must not be an afterthought once an incident closes.

## 25. Secure development workflows by task

Teams have diverse needs; local data policy must define valid paths for each workflow rather than issuing a lone “do not use production” decree.

| Workflow | Default dataset | Exception requiring approval |
| --- | --- | --- |
| Unit tests | Tiny synthetic fixtures | None |
| Integration tests | Synthetic multi-tenant DB | Real subset usually unnecessary |
| API contract tests | Synthetic requests/responses | Approved redacted sample when data-dependent |
| UI/manual QA | Synthetic user accounts | Controlled restricted evidence demo |
| Load/performance | Generated workload/statistical synthetic | Production-derived distribution review |
| Migration rehearsal | Synthetic seeded schemas/historical versions | Restricted rehearsal in-place |
| Incident debugging | Safe logs/query facts | Case-scoped restricted source evidence |
| Security fuzzing | Synthetic payloads/secret-shaped strings | No real credentials |
| Model evaluation | Synthetic/approved benchmark data | Specialized privacy-reviewed dataset |
| Partner integration | Sandbox credentials and fake records | Restricted partner certification |
| Developer onboarding | Public docs + synthetic seeds | Never distribute raw dumps |
| Production support | Remote in-place scoped access | Local extract only as last resort |
| Training/demo | Synthetic names/documents/screenshots | Avoid actual customers |
| Data science exploration | Approved restricted environment/aggregates | Local copy with explicit controls only |

### 25.1. Golden paths reduce shadow workflows

Provide a **one-command synthetic seed**, versioned fixtures, predictable service emulators, and safe request examples. When developers can easily run tests without a production snapshot, data exposure drops **without sacrificing test quality**.

### 25.2. Build/test dependencies must not gain automatic data access

A dependency post-install script or test runner plugin can execute commands and make network calls. Use **dependency controls, lockfiles, sandboxing, approved package registries, and least-privileged CI identities**; never keep production secrets alongside test workspaces.

### 25.3. Distinguish sandbox accounts from production-like accounts

A SaaS “sandbox” may still contain **real customer emails/phones** imported from CRM, or hold valid API keys wired to production. Classification must reflect **actual data/credentials**, not the environment name.

## 26. Local developer data with multi-tenancy and authorization testing

A test dataset needs to represent **tenant isolation**, without using two real tenants to build test cases.

### 26.1. Synthetic tenant matrix

| Fake actor | Tenant | Record accessed | Expectation |
| --- | --- | --- | --- |
| Customer Alpha | A | Order A-001 | Allow minimal status |
| Customer Alpha | A | Order B-001 | Deny |
| Support assigned A | A | Ticket A-101 | Allow approved fields |
| Support unassigned A | A | Ticket A-102 | Deny |
| Customer Beta | B | Order A-001 | Deny |
| Synthetic admin | A/B per scoped role | Task-granted record | No default wildcard |
| Synthetic export service | A | Selected orders/time window | Projection/budget |
| Synthetic AI tool | A | Minimal status facts | No full profile |

### 26.2. Simulating sensitive categories

Create fake identity document layouts or fake payment instruments using **test-only formats**, tagged `is_synthetic=true`, and never use numbers/documents that could belong to real people. To test detection, use **controlled synthetic marker strings** and verify DLP behavior; avoid taking real passport scans “to test OCR accuracy better.”

### 26.3. Testing authorization requires no production customers

Two fake tenants with colliding resource IDs and revoked roles suffice to catch many **IDOR, missing tenant join, session pooling, and RLS bypass** bugs. Real data can even mask bugs because IDs are globally unique and edge-case relations are rarer.

## 27. Data access by profile: local, test, staging, production

A Spring Boot application may define profiles, yet **a profile name is not a security boundary**. Verify the actual active datasource, credentials, network, and data origin.

### 27.1. Separation of responsibilities

| Environment | Default data | App role/principal |
| --- | --- | --- |
| Local developer | Synthetic test-only | Local restricted test role |
| CI unit/integration | Synthetic seeded | Ephemeral CI test role |
| Shared staging | Synthetic or approved sanitized | Per-team scoped role |
| Restricted test enclave | Approved sensitive subset | Case-specific access and retention |
| Production | Actual business data | Strict task/service roles |
| DR/recovery | Actual backups/historical data | Separate incident/restore authority |

### 27.2. Never fall back datasources to production

If a test DB environment variable is missing, the app should **fail fast**, never silently pick up a production URL from a global shell/secret store. Add runtime checks on **database host/account/instance identity, project allowlist, schema marker, and network policy**; test failure paths.

### 27.3. Staging is not an automatic landing zone for raw production

A staging environment may have broader logging, vendor access, less restrictive IAM, or different snapshots than production. If a snapshot is needed for release testing, route it through **approved sanitization/controlled restore**; never treat “staging is internal-only” as sufficient evidence.

### 27.4. Production read access is not export authority

JIT/break-glass production access supports operations; that privilege does not grant authority to **export tables, copy locally, paste into AI prompts, or store in tickets**. Enforce **action-specific data export policies** and audits.

## 28. Policy-as-code for Local developer data

The YAML below is an **illustrative internal policy** for a system governing development workspaces and data export approvals. It is **not a configuration that can be loaded directly** into Spring Boot, Docker, MDM, DLP, cloud providers, or legal systems. **`approved`** references are meaningful only when configured, approved, and verified in a real environment.

~~~yaml
policy_id: local-developer-data-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Development and testing
topic: Local developer data

sources_of_truth:
  task_registry: approved-development-tasks
  classification: verified-data-category-and-label-catalog
  record_owner: authorized-data-owners
  processing_purpose: reviewed-purpose-and-necessity-matrix
  identity_and_device: trusted-actor-device-posture-registry
  recipients: approved-local-remote-and-tool-recipient-registry
  data_copy_inventory: versioned-export-and-derived-copy-ledger
  retention: reviewed-record-class-purpose-retention
  legal_hold: scoped-authorized-preservation
  deletion: source-and-derivative-disposition-ledger

defaults:
  use_production_data_locally: DENY
  source_data_without_provenance: QUARANTINE_AND_REVIEW
  unknown_classification: RESTRICT_AND_REVIEW
  unknown_device_or_recipient: DENY
  unrestricted_raw_database_dump: DENY
  full_customer_entity_test_fixture: DENY
  secret_in_repo_or_ci_artifact: DENY_AND_INCIDENT_REVIEW
  raw_request_response_in_logs: DISABLED
  raw_sql_bind_parameters_in_logs: DISABLED
  unapproved_cloud_sync_of_sensitive_artifacts: DENY
  unapproved_ai_upload_of_sensitive_artifacts: DENY
  missing_expiry_for_restricted_local_copy: DENY
  unknown_copy_disposition: PENDING_NOT_VERIFIED

development_data_tiers:
  - id: synthetic_default
    category: synthetic_fixture
    default_approval: ALLOW
    requirements:
      - no_real_person_linkage
      - no_live_credentials
      - deterministic_or_documented_generation
      - project_scoped_ownership
      - safe_examples_and_fixtures
    allowed_workflows:
      - unit_test
      - integration_test
      - contract_test
      - local_demo
      - controlled_load_test

  - id: sanitized_approved_subset
    category: production_derived_minimized
    default_approval: REVIEW
    requirements:
      - documented_business_necessity
      - approved_data_owner_and_purpose
      - source_side_projection_and_transform
      - reidentification_risk_review
      - exact_fields_rows_and_time_window
      - verified_managed_destination
      - expiry_and_copy_disposition
    forbid:
      - raw_authentication_secrets
      - unrestricted_identity_document_copies
      - personal_cloud_sync
      - arbitrary_ai_provider_upload

  - id: restricted_exception
    category: actual_sensitive_evidence
    default_approval: DENY_UNLESS_CASE_APPROVED
    requirements:
      - exact_incident_or_case_ref
      - exceptional_necessity_vs_synthetic_or_in_place_debug
      - data_owner_security_privacy_records_review_as_applicable
      - managed_device_or_restricted_workspace
      - scoped_actor_and_file_access
      - encryption_and_egress_controls
      - shortest_approved_access_window
      - no_unapproved_debug_logging
      - copy_inventory_and_cleanup_owner
      - verified_disposition_or_reported_residuals

local_surfaces:
  files:
    allowed_root_ref: managed-project-data-workspace
    deny_unapproved_user_personal_sync_folders: true
    filename_no_raw_person_identifiers: true
  databases:
    allowed_sources: [synthetic_seed, approved_transformed_subset]
    production_database_endpoint_for_local_tests: DENY
    require_test_only_principal: true
    exposed_network_interfaces: project_approved_only
    query_result_logs: metadata_only
  containers:
    verify_named_volumes_and_bind_mounts: true
    deny_raw_customer_dumps_in_image_layers: true
    container_stop_not_equal_data_delete: true
  ide_and_debug:
    extension_approval_required_for_sensitive_workspaces: true
    no_raw_data_in_screenshots_or_support_tickets: true
    inspect_local_history_and_profiler_copies: true
  git_and_ci:
    scan_staged_and_server_side_changes: true
    production_examples_in_docs_or_fixtures: DENY
    large_data_artifacts_require_review: true
    secret_exposure_triggers_rotation_review: true
  ai_and_external_tools:
    use_synthetic_prompts_by_default: true
    verify_exact_provider_tenant_region_and_retention: true
    restrict_agent_workspace_and_tool_scope: true
    no_full_log_or_dump_upload_by_default: true
  backup_and_sync:
    register_sensitive_derived_copies: true
    verify_processor_destination_and_retention: true
    restore_reapplies_current_deletion_acl_labels: true

diagnostics:
  fields_allowed:
    - safe_operation_ref
    - safe_task_ref
    - data_category_code
    - synthetic_fixture_version
    - query_template_code
    - error_class
    - duration_bucket
    - record_count_bucket
    - decision_code
  fields_prohibited:
    - raw_customer_contact
    - identity_document_bytes
    - live_authentication_token
    - full_sql_bind_parameters
    - raw_http_body
    - signed_data_url
    - raw_ai_prompt_with_sensitive_content
  crash_dump:
    default: RESTRICTED_REVIEW
    require_owner_ttl_and_evidence: true

export_workflow:
  require_authorized_task: true
  require_source_side_minimization: true
  require_data_classification_before_transfer: true
  require_destination_device_and_tool_policy: true
  record_source_and_destination_copy_lineage: true
  review_reidentification_risk: true
  require_expiry_owner_cleanup_and_readback: true

deletion_and_offboarding:
  no_assumption_that_file_delete_removes_backups: true
  workspace_teardown_must_verify_expected_assets: true
  respect_legal_hold_and_record_specific_obligations: true
  revoke_credentials_when_device_or_actor_access_ends: true
  external_copy_statuses:
    - NOT_REQUESTED
    - REQUESTED
    - ACKNOWLEDGED
    - CONFIRMED_IN_SCOPE
    - UNKNOWN_RESIDUAL
  evidence_metadata_only: true

review_triggers:
  - new_real_data_source_or_production_access
  - new_pii_category_or_sensitive_fixture
  - new_ide_extension_ai_provider_or_cloud_sync_tool
  - new_ci_runner_or_hosted_test_service
  - changed_device_management_or_backup_behavior
  - new_db_dump_export_format_or_message_schema
  - identity_device_credential_or_role_change
  - data_deletion_hold_or_retention_policy_change
  - lost_device_or_data_exposure_incident
~~~

### 28.1. A policy file does not block data copying by itself

Items such as **`production_database_endpoint_for_local_tests: DENY`** must be translated into **network/credential permissions, application test-guards, approval workflows, and runtime verification**. A developer can still use another tool if IAM/egress is not designed properly. Map **policy intent → actual PEP → observed outcome → evidence**.

### 28.2. Classify per purpose and per copy

A sanitized dataset may be permissible for a SQL bug yet prohibited inside an AI coding assistant; a device may be managed while a cloud sync tool is unapproved. **Approval scoped to one workflow does not automatically extend to every application running on the laptop**.

### 28.3. Do not treat examples as legal policy

Do not infer retention periods or privacy jurisdiction from CONFIDENTIAL/RESTRICTED labels. Actual rules on retention, data transfers, and device monitoring require **review under applicable laws, contracts, owners, and record classes**.

## 29. Pseudocode: approving a development dataset

The following is **Python-like pseudocode** with hypothetical interfaces. It runs no real SQL, transfers no files, and implements no production access control. Its purpose is to describe the **correct decision order and evidence**.

~~~python
def request_developer_dataset(actor, task_ref, source_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved(task_ref, identity)

    if task is None or not task.requires_data_reproduction:
        return {"decision": "DENY", "reason": "task_not_approved"}

    if services.synthetic.can_reproduce(task):
        return {
            "decision": "USE_SYNTHETIC",
            "fixture_ref": services.synthetic.approved_fixture(task).safe_ref
        }

    source = services.catalog.current_record_or_dataset(
        source_ref, tenant_scope=task.authorized_tenant_scope
    )
    if source is None or source.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "source_unavailable"}

    if not services.authz.can_request_data_export(
        identity, task, source, action="EXPORT_FOR_DEBUGGING"
    ):
        return {"decision": "DENY", "reason": "no_export_authority"}

    classification = services.classification.verified_for_source(source)
    if classification is None:
        return {"decision": "REVIEW", "reason": "classification_unknown"}

    if services.remote_debug.approved_in_place_path_exists(task):
        return {
            "decision": "USE_RESTRICTED_REMOTE_DEBUG",
            "workspace_ref": services.remote_debug.safe_workspace_ref(task)
        }

    destination = services.device_registry.verified_destination(
        identity, task.local_workspace_ref
    )
    if destination is None or not destination.meets_required_posture:
        return {"decision": "DENY", "reason": "destination_not_approved"}

    approval = services.approvals.restricted_export_approval(
        identity=identity,
        task=task,
        source=source,
        classification=classification,
        destination=destination,
    )
    if approval is None or not approval.is_current:
        return {"decision": "DENY", "reason": "approval_missing"}

    contract = services.export_contracts.scoped_for(task, approval)
    if not services.contracts.field_row_time_necessity_verified(contract):
        return {"decision": "REVIEW", "reason": "scope_not_minimal"}

    plan = services.exports.prepare_source_side_transform(
        source=source,
        approved_fields=contract.fields,
        approved_records=contract.record_refs,
        approved_window=contract.time_window,
        transform_ref=contract.transform_ref,
    )
    if not services.privacy.reidentification_risk_acceptable(
        plan, contract, destination
    ):
        return {"decision": "DENY", "reason": "residual_linkability"}

    if not services.lifecycle.expiry_cleanup_owner_verified(
        plan, task, destination
    ):
        return {"decision": "DENY", "reason": "no_disposition_plan"}

    services.audit.metadata_only(
        action="DEV_DATASET_EXPORT_APPROVED",
        safe_task_ref=task.safe_ref,
        safe_source_ref=source.safe_ref,
        contract_ref=contract.safe_ref,
        classification_code=classification.code,
        destination_ref=destination.safe_ref,
        approval_version=approval.version,
    )
    return {
        "decision": "ALLOW_SCOPED_TRANSFORM_ONLY",
        "plan_ref": plan.safe_ref,
        "contract_ref": contract.safe_ref,
        "expires_at_ref": plan.approved_expiry_ref,
    }
~~~

### 29.1. Only the source pipeline creates datasets

After ALLOW, a **trusted source-side processor** must perform projection/masking and inspect the resulting dataset; developers must never switch to **`SELECT *` and pull a raw dump locally to mask**. Validate actual output fields, content categories, size, destination, and rejected unknowns.

### 29.2. “Synthetic is insufficient” must be substantiated

If the bug is merely a timestamp or encoding issue, it can be reproduced with a **crafted synthetic record**. Never cite “hard to debug” as justification for a full production snapshot. Approval must **state the exact reproduction gap** and examine lower-data alternatives.

### 29.3. Approval does not authorize indefinite retention

An approved export must have a **copy registry, expiry, review, and cleanup evidence**. When a task ends early or a user withdraws authorization per policy, usage may need to stop and copies may need disposition before the standard TTL.

## 30. Pseudocode: transferring reduced data and verifying outputs

Once a plan is approved, execution requires **version-fenced reads, source-side transforms, schema/category validation, and destination controls**. The pseudocode below illustrates logic and does not implement encryption algorithms or real network transfers.

~~~python
def create_approved_debug_artifact(plan_ref, services):
    plan = services.exports.resolve_approved_current_plan(plan_ref)
    if plan is None or plan.is_expired:
        return {"status": "DENIED", "reason": "plan_expired"}

    if not services.authz.revalidate_export_plan(plan):
        return {"status": "DENIED", "reason": "authority_changed"}

    source = services.sources.versioned_source(plan.source_safe_ref)
    if source is None or source.version != plan.source_version:
        return {"status": "REVIEW", "reason": "source_version_changed"}

    # All raw input processing occurs inside the approved source-side zone.
    projected = services.source_reader.read_authorized_projection(
        source=source,
        field_allowlist=plan.allowed_fields,
        record_scope=plan.allowed_record_scope,
        time_window=plan.approved_window,
    )

    transformed = services.sanitizer.run_approved_transform(
        projected, policy_ref=plan.transform_ref
    )
    if not services.validator.matches_approved_output_schema(
        transformed, plan.output_contract_ref
    ):
        return {"status": "REVIEW", "reason": "output_schema_violation"}

    if not services.validator.passes_category_and_marker_checks(
        transformed, plan
    ):
        return {"status": "REVIEW", "reason": "sensitive_data_detected"}

    if not services.validator.within_row_field_byte_budget(
        transformed, plan
    ):
        return {"status": "DENIED", "reason": "export_budget_exceeded"}

    artifact = services.secure_transfer.publish_for_approved_destination(
        data=transformed,
        destination_ref=plan.destination_safe_ref,
        expiry_ref=plan.approved_expiry_ref,
        encrypt_with_approved_key_domain=True,
    )

    services.copy_ledger.register(
        artifact_ref=artifact.safe_ref,
        source_ref=source.safe_ref,
        transform_ref=plan.transform_ref,
        destination_ref=plan.destination_safe_ref,
        label=artifact.effective_label,
        expiry_ref=plan.approved_expiry_ref,
        owner_ref=plan.owner_safe_ref,
    )
    services.audit.metadata_only(
        action="DEV_ARTIFACT_TRANSFERRED",
        safe_artifact_ref=artifact.safe_ref,
        safe_plan_ref=plan.safe_ref,
        row_count_bucket=artifact.row_count_bucket,
        outcome="TRANSFERRED_PENDING_LOCAL_REVIEW",
    )
    return {
        "status": "TRANSFERRED_PENDING_LOCAL_REVIEW",
        "artifact_ref": artifact.safe_ref,
    }
~~~

### 30.1. Content validation does not prove anonymization

A scanner may miss **rare combinations, quasi-identifiers, or external linkage**. Techniques such as anonymization/pseudonymization require a **context- and purpose-based risk assessment**, not merely clean regex scans.

### 30.2. Do not log payloads on pipeline failure

A failed transform can generate a stack trace containing raw rows. Log only **safe reason codes, stage, field-path codes, and policy version**; keep raw evidence inside the restricted processor if authorized, never in tickets/default logs.

### 30.3. Every recipient is a policy boundary

An artifact permitted on a managed laptop is not automatically permitted for **upload to cloud AI, external email, or shared CI runners**. Data contracts define **allowed tools, recipients, and onward sharing restrictions** per task.

## 31. Pseudocode: teardown and copy inventory verification

**Cleanup** must avoid two failures: **deleting out-of-scope resources** and **reporting deletion complete while copies remain**. This pseudocode uses guards and readback; it is not a bulk file deletion script or actual secure erase.

~~~python
def close_development_data_case(task_ref, actor, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.resolve_task_for_disposition(task_ref, identity)

    if task is None or not services.authz.can_dispose_task_copies(identity, task):
        return {"result": "DENIED"}

    copies = services.copy_ledger.scoped_copies_for_task(task.safe_ref)
    results = []

    for asset in copies:
        if not services.copy_ledger.owner_and_scope_verified(
            asset, task.safe_ref
        ):
            results.append((asset.safe_ref, "REVIEW_SCOPE"))
            continue

        hold = services.legal_hold.active_for_asset(asset)
        retention = services.retention.current_rule_for(asset)
        if hold is not None or not retention.permits_disposition:
            services.copy_ledger.restrict_normal_access(asset.safe_ref)
            results.append((asset.safe_ref, "RESTRICTED_PRESERVATION"))
            continue

        if not services.devices_or_stores.is_authorized_cleanup_target(asset):
            results.append((asset.safe_ref, "UNKNOWN_TARGET"))
            continue

        requested = services.cleanup.request_exact_target_disposition(
            asset.safe_ref,
            expected_owner=asset.owner_safe_ref,
            expected_version=asset.version,
        )

        # An API ACK or file delete request is not verified cleanup.
        observed = services.cleanup.readback_disposition_state(asset.safe_ref)
        if requested.accepted and observed.confirmed_in_scope:
            services.copy_ledger.mark_verified_disposed(asset.safe_ref)
            results.append((asset.safe_ref, "VERIFIED_IN_SCOPE"))
        else:
            services.copy_ledger.mark_pending_or_unknown(asset.safe_ref)
            results.append((asset.safe_ref, "PENDING_OR_UNKNOWN"))

    services.audit.metadata_only(
        action="DEV_DATA_CASE_DISPOSITION_REVIEWED",
        task_ref=task.safe_ref,
        status_counts=services.audit.safe_counts(results),
    )
    return {
        "result": "REVIEWED_WITH_PER_COPY_EVIDENCE",
        "status_counts": services.audit.safe_counts(results),
    }
~~~

### 31.1. Readback must match each store type

- For **local files**: verify path/permissions/state and snapshot/backup mapping per policy.
- For **databases**: verify DB/schema/volumes/snapshots, not only empty tables.
- For **Git**: inspect current refs/history, remotes, and caches in scope.
- For **cloud sync**: inspect version histories and provider deletion processes where supported.
- For **AI/vendors**: distinguish deletion request/acknowledgment from confirmed status with evidence.
- For **CI artifacts**: verify artifact expiration and runner workspace cleanup.
- For **quarantined evidence**: respect scoped legal holds and case retention.

### 31.2. If cleanup cannot be verified, record UNKNOWN

A copy may reside on an external laptop or immutable backup without inspection access. Report **residual risk and owner follow-up**, never mark a false SUCCESS. Apply **credential revocation/access restrictions** to mitigate risk while awaiting disposition.

### 31.3. Do not infer cryptographic erasure from a flag

A disabled key does not prove copies **already decrypted or encrypted under another key** are gone. Crypto-shredding depends on **key domain/uniqueness, backups, and surviving plaintext copies**, requiring dedicated security review.

## 32. Negative/positive test suite for Local developer data

Use **synthetic fixtures and disabled test secrets**. Never put production PII or real credentials into CI/IDE/AI just to test a detector.

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | Developer requests full production DB dump for UI bug | Deny; synthetic repro |
| T02 | Debug task purpose/owner missing | Deny/review |
| T03 | User has prod read privilege without export permission | Deny local transfer |
| T04 | Export plan fields exceed necessity | Reject scope |
| T05 | Source-side sanitizer has not run | No local export |
| T06 | Sanitizer reports clean but unknown nested JSON exists | Restrict/review |
| T07 | Dataset with hashed emails remains linkable | Do not auto-label PUBLIC |
| T08 | Deterministic token mapping exported alongside dataset | Deny mapping transfer |
| T09 | Fake dataset mixed with 1 real production record | Provenance/category FAIL |
| T10 | AI generator reproduces a rare real person | Privacy risk review |
| T11 | Synthetic test fixture uses a valid prod API key | Secret scanner FAIL + response |
| T12 | `.env` holds live token despite `.gitignore` | Local credential policy FAIL |
| T13 | Dev fixture committed to Git | Pre-commit/server-side scan FAIL |
| T14 | Git history holds secret though current tree is clean | Incident/copy review |
| T15 | LFS/CI retains old customer CSV after `git rm` | Disposition incomplete |
| T16 | Docker container down but named volume persists | Local inventory pending |
| T17 | Docker image `COPY`s customer dump into layer | Build artifact scan FAIL |
| T18 | Compose publishes database to public interface | Network posture FAIL |
| T19 | Testcontainers profile mistakenly connects to production host | Hard fail before query |
| T20 | CI logs full SQL bound phone number | Metadata-only telemetry test FAIL |
| T21 | Debugger screenshot displays real identity document | Reject general sharing |
| T22 | IDE extension uploads raw workspace unapproved | Provider/permission DENY |
| T23 | AI coding assistant given real support ticket | Prompt minimization FAIL |
| T24 | Browser HAR contains Cookie/Authorization header | Sanitize/protect, no general ticket |
| T25 | Postman collection syncs production OAuth refresh token | Secret/recipient control FAIL |
| T26 | Clipboard history auto-syncs token | Device/tool policy violation |
| T27 | Terminal command records literal password in history | Secret handling violation |
| T28 | Heap dump contains full `CustomerEntity` | Restricted evidence workflow |
| T29 | Local test screenshot shows real customer name | Synthetic/crop/redact |
| T30 | Raw CSV file sits in personal cloud sync path | Deny/restrict transfer |
| T31 | BYOD fails device posture | Restricted data not allowed |
| T32 | Shared workstation pair session retains token | Session cleanup/role checks |
| T33 | Port-forward opens prod DB to unapproved local tools | Deny/incident review |
| T34 | Staging DB holds real PII under name `sandbox` | Classify actual content; restrict |
| T35 | Quarantine folder has no TTL | Governance FAIL |
| T36 | Test log contains signed URL to evidence | Safe ref/no bearer links |
| T37 | Synthetic marker appears in default error report | Diagnostics sanitization FAIL |
| T38 | Multi-tenant fake test missing tenant predicate | Authorization negative test FAIL |
| T39 | Deleted synthetic record remains in local search index | Reindex/deletion guard test FAIL |
| T40 | Backup restore brings back disposed dataset | Restore reconciliation FAIL |
| T41 | Developer leaves project with uninventoried local DB copy | Offboarding incomplete |
| T42 | Remote dev workspace auto-syncs Downloads | Destination review needed |
| T43 | DLP detector cannot read password-protected ZIP | UNKNOWN/UNSCANNABLE, not clean |
| T44 | Admin tries to delete all Docker volumes without scope | Cleanup operation DENY |
| T45 | Support evidence retained under legal hold | Restricted preservation; no normal use |
| T46 | AI vendor acknowledges request but has not confirmed deletion | PENDING not VERIFIED |
| T47 | Device encrypted but raw dump sits in Downloads | Still a minimization violation |
| T48 | Static test credential matches production | Credential separation FAIL |
| T49 | Export file named with raw customer email | Filename classification test FAIL |
| T50 | JSON sample is synthetic but source URL has signed token | No-copy/secret check FAIL |
| T51 | Query fetches one row yet includes passport scan | Field necessity FAIL |
| T52 | Log records only safe event code and synthetic result | Positive diagnostic test PASS |
| T53 | Testcontainers uses generated multi-tenant DB | Positive integration test PASS |
| T54 | Authorized restricted remote debug pulls no raw locally | Positive controlled workflow |
| T55 | Case-specific approved transformed subset has TTL/copy ledger | Positive exception test |
| T56 | Workspace teardown readback complete, residual exceptions noted | Positive lifecycle test |
| T57 | Synthetic performance dataset preserves schema/index skew | Positive correctness/performance |
| T58 | Business task still succeeds with reduced fields | Positive utility test |

### 32.1. Test the data path, not just the redaction function

A pipeline may redact properly in code while **ORM debug/loggers, SQL drivers, Git, CI runners, IDE plugins, AI assistants, or cloud backups** still store raw data before or after. Tests must traverse **source → extract → transform → workspace → tool/SDK → artifact → sync → cleanup**.

### 32.2. Use controlled synthetic markers

Create fake markers such as **`SYNTHETIC_TEST_CREDENTIAL_ONLY`** or **`synthetic@example.test`** to detect accidental logging. Never use these markers against endpoints holding real credentials. To test detectors on complex formats, use **test-owned fixtures belonging to no real person**, never copied production passports/phones.

### 32.3. Test business outcomes as well

A policy banning all non-source datasets can block developers from reproducing bugs and encourage shadow copies. Positive tests must prove **synthetic fixtures catch regressions**, remote debugging succeeds when approved, performance matches workload, and cleanup does not wipe other projects.

## 33. KPIs: measuring risk, coverage, and Developer Experience

| KPI | Suggested measurement | Caveats |
| --- | --- | --- |
| **Synthetic-first coverage** | Dev/test workflows using approved synthetic / all discovered | Shadow workflows may be missing |
| **Restricted local copy count** | Verified active sensitive local copies in scope | Do not treat unscannable as zero |
| **Source-side minimization rate** | Approved exports processed pre-transfer / total real-data exports | Local masking does not count |
| **Local data provenance coverage** | Copies with source/category/owner/purpose / discovered | Do not drop UNKNOWN from denominator |
| **Time to synthetic reproduction** | From bug to reproducible fixture | Must also measure correctness |
| **Secrets-in-artifacts incidents** | Verified leaks in Git/CI/IDE logs | Scanners have blind spots |
| **Device compliance for exceptions** | Approved sensitive workspaces on managed devices | Does not prove data necessity |
| **Data-copy lineage coverage** | Tracked local/remote copies / all discovered copies | Backup/AI/clipboard may be UNKNOWN |
| **Expired dataset backlog** | Copies past TTL not yet disposed | Valid holds reported separately |
| **Verified cleanup rate** | Copies with observed disposition / due copies | Request/ACK is not verified |
| **Re-identification review coverage** | Sanitized subsets risk-reviewed / approved subsets | Masking is not auto-anonymous |
| **AI/external recipient compliance** | Transfers to approved tools/tenants / observed transfers | Unobserved egress must be reported |
| **ORM/API diagnostics safety** | Tested paths without raw PII logs / tested paths | Synthetic tests do not cover all payloads |
| **Unsupported file ratio** | UNKNOWN/UNSCANNABLE local assets / discovered | 0 matches is not 0 risk |
| **Sandbox isolation** | Test DBs/roles verified separated from production | Network bypass still needs checks |
| **Offboarding data closure** | Projects/devices with copy disposition evidence | Missing inventory is a gap |
| **Developer task completion** | Approved dev tasks solved with safe data | Deny-all can hurt quality |
| **Performance overhead** | Latency/provision/cleanup cost | Must balance against privacy risk |
| **Incident response completeness** | Secret rotation, copy mapping, lifecycle actions | “Token removed” is insufficient |

### 33.1. Denominator example

Suppose a team discovers **160 developer data workflows**: **100** run with approved synthetic fixtures and verified tests; **25** use masked data without a re-identification assessment; **15** use staging with unclear provenance; **12** are case-approved remote debug sessions without checked copy paths; **8** are unowned legacy scripts. Then **verified synthetic-first coverage = 100/160 = 62.5%**. The remaining groups must be classified as **verified restricted, pending review, or UNKNOWN**—never excluded from the denominator to report 100%.

### 33.2. Discovered raw copies are not all existing raw copies

If an endpoint scanner finds 0 production dumps, there may still be **encrypted archives, VM snapshots, AI prompt histories, removable drives, or cloud backups** outside coverage. Dashboards should state **device/tool coverage and last verified time**, rather than claiming zero system-wide risk.

### 33.3. Test quality is a critical dimension

A synthetic dataset can be safe yet too simplistic, missing bugs involving **Unicode, nulls, concurrency, tenant joins, schema drift, and numeric precision**. Measure **regression detection/coverage, reproducibility, and time-to-fix** alongside sensitive data exposure.

### 33.4. Do not turn metrics into excessive employee surveillance

Measure **policy outcomes at the project/workflow level and in safe aggregates**, avoiding collection of full personal desktop histories, filenames/URLs, or screenshots without authority/purpose. Dashboard data also requires IAM and retention.

## 34. Governance, responsibilities, and approvals

| Role | Responsibilities |
| --- | --- |
| **Product/Engineering owner** | Confirm bug/test objective and required data |
| **Data owner** | Approved fields/records, classification, necessity |
| **Data steward** | Source inventory, lineage, data quality, and synthetic mappings |
| **Security/Endpoint team** | Device posture, EDR/MDM, permissions, egress, incidents |
| **Privacy/Legal/Records** | Processing purpose, retention/hold, transfer restrictions |
| **Developer team** | Never copy raw ad hoc; write fixtures and perform cleanup |
| **DBA/Data platform** | Source-side projection/sanitization, DB roles, backups |
| **QA/Test architect** | Realistic synthetic fixtures and test coverage |
| **CI/DevOps** | Runner isolation, secret scanning, artifact expiry |
| **SRE/Observability** | Safe logs, traces, heap/crash dump policies |
| **AI tool owner** | Approved provider/tenant, agent scope, prompt retention |
| **IT/Device owner** | Laptop and local backup/sync configuration |
| **Incident Response** | Credential revocation, data exposure triage |
| **Independent assessor** | Sampled evidence, coverage gaps, and exceptions |

### 34.1. Re-review triggers

- A new **data source, field category, production endpoint, or credential type**.
- Changes to **local DB tools, Docker/Podman engines, IDEs, debuggers, extensions, or AI assistants**.
- Adding **cloud sync, remote development, APM, crash uploads, or vendor processors**.
- Moving to **personal/BYOD devices**, or changes in device ownership/MDM posture.
- Changes to **sanitization algorithms, synthetic generators, or schemas**.
- Adding **CI runners, third-party test environments, load test datasets, or export recipients**.
- Changes to **retention, legal holds, erasure, backup/restore, or offboarding**.
- A **raw secret/PII leak in Git/logs/AI/tickets** or an incident requiring response.
- A scanner losing permissions/failing, leaving coverage UNKNOWN.
- A production-derived dataset used outside its approved task.

### 34.2. Exceptions must be bounded

Exceptions require **specific issue/task, exact rows/fields, actor/device, approved purpose, source-side transformation, expiration, reviewed recipient tools, backup impacts, and cleanup owner**. “The backend team needs production data to debug” is not a properly scoped approval.

### 34.3. Separate authority for creating extracts, receiving extracts, and verifying cleanup

Someone authorized to administer a production DB should not unilaterally copy all data to a laptop; someone reviewing mask quality may not need to see raw values; someone confirming data cleanup does not necessarily need to hold the raw copy. **Separation of duties** reduces accidental misuse and insider compromise.

## 35. Phased safe implementation plan

### 35.1. Phase A — Discover and establish the golden path

1. Inventory **developer tools and data surfaces** per project.
2. Identify **actual data categories/source provenance** in current fixtures.
3. Classify **raw production copies, sanitized derivatives, synthetic data, and unknown assets**.
4. Build **reproducible synthetic generators** for databases/APIs/messages/screenshots.
5. Provide a **one-command local environment setup** with test-only dependencies.
6. Attach **owners/retention/cleanup instructions** to dev workspace contracts.
7. Create a **safe bug-reporting template** that does not require full HTTP bodies.

### 35.2. Phase B — Preventive guardrails

1. Block **production DB endpoints** in test profiles/network policies.
2. Enable **repo/CI secret and sensitive fixture scanning** and classify artifacts.
3. Configure **metadata-only logging**; inspect JDBC/Hibernate, HTTP, and APM.
4. Add checks for **Docker image layers, volumes, and exposed local ports**.
5. Evaluate **IDE extensions/AI tooling/cloud sync recipients**.
6. Standardize the **approved sanitized/export pipeline** inside a source-controlled zone.
7. Enforce **managed device requirements** for exception cases.

### 35.3. Phase C — Restricted exceptions and lifecycle

1. Prioritize **remote in-place debugging** with scoped access.
2. Create local copies only when **synthetic cannot reproduce and remote is insufficient**.
3. Review **row/field/time necessity, re-identification, and approval**.
4. Record **source→copy→recipient lineage** and hard expiry/cleanup owner.
5. Inspect **backup/sync/AI/CI tool paths** prior to transfer.
6. Produce **safe evidence** for validation and cleanup; distinguish pending/verified.
7. Run tabletop drills for **lost devices, Git secret leaks, and test dump incidents**.

### 35.4. Phase D — Continuous assurance

1. Reconcile **copy inventories and per-device/project approvals**.
2. Test **synthetic data quality and bypass/sync paths**.
3. Measure **privacy compliance alongside developer productivity**.
4. Track **expired datasets, old Docker volumes, stale IDE caches, and CI artifacts** within scope.
5. Review **new vendors, IDE/AI features, credentials, and backup/restore policies**.
6. Report **verified, pending, unknown, and residual copies**.
7. Halt or redirect workflows when policy cannot guarantee required minimization.

### 35.5. Rollback does not mean opening production data

If a synthetic seed pipeline breaks, **roll back the generator or use approved remote debugging**—never let the whole team import raw production dumps “for a few days” without controls. Rollback plans must preserve both **business continuity and data minimization**.

## 36. Case study: downloading a production database to a laptop to debug one order

**Context:** A retail platform runs Spring Boot, PostgreSQL, Redis, Kafka, and an image upload service. A bug causes some delivery orders to display an incorrect `DELAYED` status. A developer with production read access takes a **full PostgreSQL dump** and loads it onto a corporate laptop to reproduce the defect. The data includes:
- Customer contact records, delivery addresses, and support notes.
- Some rows containing **identity-document references, financial flags, and secrets in integration settings**.
- Multiple tenants and years of history.
- Event/outbox tables, retry payloads, and soft-deleted rows.

The developer imports the dump into a Docker volume, enables Hibernate bind logging, takes an error screenshot, pastes sample SQL results into an issue tracker, and asks an AI coding assistant to analyze the full stack trace. The repo avoids committing the dump thanks to `.gitignore`, yet the machine has **automatic cloud backup** and the Docker volume remains after stopping the container. Weeks later, the developer leaves the project.

### 36.1. Issues by data boundary

| Boundary | Mistake | Impact |
| --- | --- | --- |
| Production → laptop | Unnecessary full dump | Raw PII/secrets copied |
| Data inventory | No source/copy ledger | Unknown where data resides |
| Docker | Persistent named volume | Deleting SQL file does not clean DB |
| ORM logs | Bind values in console | Raw contacts/order IDs logged |
| Issue tracker | Real screenshot/SQL sample | Other users/indexers gain access |
| AI assistant | Stack trace with query params | Extra provider/copy created |
| Cloud backup | Local folder synced | Provider versions/retention unknown |
| Git | `.gitignore` leaves raw file on disk | Misplaced trust |
| Tenant access | Full multi-tenant dataset | Scope exceeds the bug |
| Offboarding | Data stays in volume/cache | Residual access risk |
| Soft delete | Historical deleted rows in dump | Reuse beyond current purpose |

### 36.2. Actual technical root cause

After analyzing via **synthetic reproduction**, the bug is an event-state JOIN missing **`tenant_id`** in the join predicate and out-of-order event processing lacking version checks. This scenario is reproducible using **two fake tenants sharing `order_ref`** and out-of-order event timestamps, with zero real customer data.

### 36.3. Remediation architecture

~~~mermaid
flowchart TD
    BUG[Delivery-status bug] --> PLAN[Document task, intended behavior, fields]
    PLAN --> SYNTHETIC[Generate synthetic multi-tenant orders and events]
    SYNTHETIC --> DEV[(Ephemeral test DB/containers)]
    DEV --> TEST[Regression tests for tenant JOIN and event version]
    TEST --> SAFE[Metadata-only logs and safe screenshots]
    PLAN --> HARD{Synthetic reproduction insufficient?}
    HARD -->|Yes| REMOTE[Approved in-place restricted diagnostics]
    HARD -->|No| TEST
    REMOTE --> EXCEPTION{Need actual subset export?}
    EXCEPTION -->|No| TEST
    EXCEPTION -->|Yes, approved| PROJ[Source-side field/row projection and transform]
    PROJ --> REVIEW[Validate categories, device, recipient and expiry]
    REVIEW --> SCOPED[(Managed restricted workspace)]
    SCOPED --> CLEAN[Copy inventory + readback disposition]
    CLEAN --> EVIDENCE[Verified/pending/residual evidence]
~~~

### 36.4. Containment and remediation of the old dump

1. Notify the **Security/Privacy/Engineering owner** per incident process; do not send extra raw copies as proof.
2. Identify **involved devices, Docker volumes, folders, IDE history, Git, CI, tickets, AI tools, and backups** within authorized scope.
3. **Contain** access and sync/egress as needed; never run indiscriminate delete scripts that destroy valid evidence.
4. Check for **live credentials** in the dump/logs; rotate/revoke via owners and assess usage.
5. Remove/restrict **issue tracker/screenshot/AI** copies via proper recipient processes, distinguishing ACK vs confirmed.
6. Dispose of **local DB dumps/volumes/logs/temporary data** under a verifiable disposal procedure.
7. Evaluate **backup versions and legal holds** before deciding on deletion; record residual copies.
8. Replace the root-cause test with a **synthetic multi-tenant fixture**.
9. Update **DB export policies, test datasource guards, logging, and developer golden paths**.
10. Record **safe incident evidence** in the copy ledger with an owner and review date.

### 36.5. Accurate post-incident reporting

A credible report might state: “The regression was reproduced and fixed using synthetic fixtures; API tests no longer load raw customer columns; in-scope local workspaces and named volumes underwent readback disposition; issue tracker attachments were access-restricted. Cloud backup/AI provider copies are tracked under separate disposition requests, currently awaiting confirmation.” Never claim **“all data was completely erased everywhere”** without verification across every recipient/backup.

## 37. Practice exercise with guided answers

### 37.1. Prompt

You are building a local environment for an online learning platform using **Spring Boot, PostgreSQL, Redis, Kafka, an object storage emulator, an OCR service, an AI coding assistant**, and CI runners. Sources include:

- **A:** `students`: email, phone, date_of_birth, verified_ID_document.
- **B:** `enrollments`: course_ref, status, next_action.
- **C:** `billing`: invoice_status, payment_token, masked_card_reference.
- **D:** `support tickets`: free-text notes, screenshots, attachments.
- **E:** `logs/events/CDC`: before/after values, retry messages, DLQs.
- **F:** `learning analytics`: cohort statistics, model embeddings.
- **G:** `secrets`: dev/test/prod API credentials, private keys, and auth tokens.

A team is currently using a **full staging DB snapshot from production**, including deleted students, for UI integration; Docker Compose uses a persistent volume, developers query a chatbot with stack traces, CI uploads all test reports, and some laptops automatically back up Documents to the cloud. When a student requests erasure, the team only truncates the local main table.

**Requirements:**

1. Define **data categories/labels** for A–G and derived copies.
2. Map **source → local tool → copy → recipient**.
3. Design a **golden synthetic seed** with multi-tenant/soft-deleted/revoked actors.
4. Write at least **10 edge cases** synthetic fixtures should include.
5. Analyze why a **staging snapshot** is not automatically sanitized.
6. Provide a **query projection** for the enrollment status screen.
7. Explain why **`hash(email)`** is not automatically anonymous.
8. Design a **Docker/Testcontainers local DB** using only test credentials.
9. Prevent **test profile fallback to the production datasource**.
10. Design **safe HTTP/SQL/exception logging**.
11. Audit IDE, shell, clipboard, browser, screenshots, and Postman histories.
12. Audit Git/CI/runner artifacts and scanner false negatives.
13. Classify the **AI coding assistant workspace**, exact provider/tenant.
14. Design a **restricted in-place debugging path** for a genuinely data-dependent bug.
15. Set requirements for **local exception approval** and source-side transforms.
16. Plan **retention/TTL/quarantine/cleanup** for raw/derived assets.
17. Outline **deletion propagation** across Redis, Kafka, logs, OCR, vectors, and backups.
18. Write at least **20 negative tests** (selected from the lesson's test catalogue).
19. Design KPIs: synthetic coverage, copy lineage, cleanup, utility, and unknowns.
20. Write a **status report** distinguishing verified actions, pending provider copies, and residual risks.

### 37.2. Guided answers

**Questions 1–4:** Classify by field/category, never by the label staging/dev. Enrollment needs only **status, next action, and safe course ref**; the synthetic generator produces **Unicode, invalid JSON, two tenants, revoked actors, soft-deleted students, out-of-order orders/messages, timeouts, and small-group analytics**.

**Questions 5–7:** Staging may contain real PII and requires source classification; export projections at the source rather than pulling full `StudentEntity` rows. `SHA-256(email)` is vulnerable to dictionary attacks and remains linkable; use controlled tokens/transforms or generate new synthetic data per purpose.

**Questions 8–10:** Use test-only credentials, ephemeral database containers, no public ports, explicit datasource allowlists, and fail-fast on prod hosts/roles. Log **operation codes, safe refs, outcomes, and timings**, never raw SQL bind values/HTTP bodies.

**Questions 11–13:** IDE caches, terminal histories, browser profiles, screenshots, API clients, and AI assistants can create copies outside the workspace. Approvals must examine **tool account/tenant, data use/retention, cloud sync, and egress**, not just Git ignore rules.

**Questions 14–16:** When production evidence is genuinely needed, prefer **scoped remote in-place diagnostics**, then a source-side transformed subset with **owner, exact rows/fields, managed device, timebox, approval, copy ledger, and cleanup plan**. Never use general CI or AI prompts for raw evidence.

**Questions 17–20:** Deleting only from the local DB is insufficient: copies exist in **volumes, Redis, message retries, OCR, vectors, CI, tickets, AI tools, and backups**. Report **verified within scope** for stores with readback, and ACK/UNKNOWN for unconfirmed processors; KPI denominators include all discovered workflows/copies.

## 38. Common misconceptions

| Misconception | Why it is wrong | What to do instead |
| --- | --- | --- |
| “Local data does not reach the Internet.” | IDEs, backups, AI, logs, and sync can transmit it | Egress/copy inventory |
| “An encrypted corporate laptop is enough.” | Running apps can read plaintext | Source minimization and device posture |
| “Staging is for testing so it has no PII.” | It may be cloned from prod | Classify the actual dataset |
| “Just a few real records are fine.” | Even one record can be sensitive | Synthetic or approved subset |
| “`SELECT`ing one row is minimal.” | It may pull full identity fields | Field-purpose projection |
| “Copying a full dump and masking locally is safe.” | Raw data was already transferred | Source-side transformation |
| “Hashing email makes data anonymous.” | Low entropy, linkability | Re-identification review |
| “Using HMAC makes it PUBLIC.” | Mapping/key and linkage still exist | Scope/TTL/key custody |
| “AI-generated synthetic data is always safe.” | Models can memorize real rows | Data source and privacy assessment |
| “`.gitignore` protects the file.” | File remains on disk/sync/IDE | Never store raw by default |
| “Deleting a Git commit revokes the secret.” | Clones/history/caches persist; token stays live | Revoke/rotate and copy review |
| “Stopping a container deletes the database.” | Named volumes still exist | Volume lifecycle verification |
| “Testcontainers cleans up every copy.” | Crash/cache/CI volumes can remain | Teardown/inventory |
| “DB bind params cannot be logged.” | Drivers/ORMs/APMs can log them | Actual logging tests |
| “Test `.env` files can hold prod tokens.” | Keys still access production | Separate secret manager identities |
| “IDE local history is harmless.” | It can retain deleted files | Tool inventory/cleanup |
| “Cropped screenshots need no check.” | Background tabs/metadata remain | Synthetic or review |
| “Postman collections are not data.” | Tokens, cookies, response samples | Recipient/sync/retention |
| “AI prompts are not exports.” | Providers may receive raw data | Provider-approved routing and minimization |
| “Provider does not train, so it stores nothing.” | Data use and retention differ | Exact settings/evidence |
| “Remote dev creates no local copies.” | Clipboard, terminal, and sync still exist | Boundary and download controls |
| “Prod read access grants copy permission.” | Export is a separate action/purpose | Restricted export authorization |
| “Masking names/emails anonymizes tickets.” | Free text/rare combos can re-identify | Content and linkage review |
| “Deleting the SQL file finishes cleanup.” | Docker volumes/WAL/backups remain | Copy-specific cleanup |
| “Truncating DB handles data subject requests.” | Caches/CDC/AI/providers still hold data | Lifecycle propagation |
| “Legal hold lets any dev access the data.” | Preservation does not grant usage rights | Case-scoped restricted access |
| “Zero detected secrets means no secrets.” | Detectors have blind spots | Source controls + UNKNOWN |
| “Logging raw payloads is mandatory for debugging.” | Safe diagnostics often suffice | Metadata-only + synthetic |
| “Doing nothing beyond banning all data is best.” | Hurts correctness, drives shadow work | Safe golden path |
| “All fake data is PUBLIC.” | May contain sensitive IP/business logic | Classify by actual content |
| “Disabling backups deletes old backups.” | Historical versions can still exist | Provider disposition/readback |
| “AI assistants only read tracked files.” | May read untracked/workspace paths | Explicit file/tool scope |
| “Deleted locally means forgotten everywhere.” | Provider/cache/Git copies differ | Evidence-scoped claims |

## 39. Local developer data implementation checklist

- [ ] Module/project has a **data owner, intended test purpose, and local data policy**.
- [ ] Inventory covers workspaces, Downloads, DBs, Docker, IDEs, browsers, terminals, and caches.
- [ ] Also lists Git, CI, sync, backups, AI tools, vendor tools, and incident attachments.
- [ ] Source datasets have **verified labels/categories and provenance**.
- [ ] UNKNOWN/UNSCANNABLE is never defaulted to PUBLIC or synthetic.
- [ ] **Synthetic-first** is the default for unit/integration/contract/demo/load tests.
- [ ] Fixtures include seeds/versions, multi-tenancy, nullables/Unicode, and edge cases.
- [ ] Real PII is not embedded in test defaults, snapshots, examples, or generated docs.
- [ ] Synthetic generators do not read raw production data by default.
- [ ] Production-to-dev exports have **necessity review, authorization, and purpose**.
- [ ] **Source-side row/field/time projection** is minimized prior to copying.
- [ ] All transformations/masking undergo **re-identification/linkability review**.
- [ ] Hashing/HMAC/tokenization are not automatically treated as anonymization.
- [ ] Real datasets, when needed, have **exact approval, actor/device, expiry, and cleanup owner**.
- [ ] **Remote restricted debugging** is prioritized over raw local exports.
- [ ] RESTRICTED data categories use specialized evidence workflows, not general fixtures.
- [ ] Devices meet managed posture before receiving sensitive local datasets.
- [ ] Local DB test-only identities hold zero production privileges.
- [ ] Test profiles **fail fast** if pointed at production hosts/accounts/instances.
- [ ] PostgreSQL/Redis/other local services do not open arbitrary public ports.
- [ ] Docker Compose/Podman/Kubernetes volumes and mounts have owners/teardown plans.
- [ ] Raw dumps/`.env` are never `COPY`ed into image layers/build caches.
- [ ] Testcontainers seed only synthetic data; runtime artifacts/volumes are checked.
- [ ] Git staged/server-side scans and secret response runbooks are active.
- [ ] CI runners, test reports, and release artifacts do not retain raw real profiles.
- [ ] IDE extensions/debuggers/local history are evaluated for file access/retention.
- [ ] Clipboard, terminal history, screenshots, and browser HARs carry no raw secrets.
- [ ] API client collections/environments do not sync production credentials.
- [ ] Logs do not record raw SQL bind values, HTTP bodies, cookies, tokens, or entity objects.
- [ ] Heap/crash dumps are classified and handled as restricted when holding sensitive memory.
- [ ] AI coding assistant/tool scopes and exact provider/tenant/region are approved.
- [ ] Real customer tickets/screenshots/database dumps are not pasted into general prompts.
- [ ] Local filenames and paths contain no raw personal identifiers.
- [ ] Cloud backup/sync destinations are inventoried and governed by category.
- [ ] BYOD/personal accounts do not receive restricted exports outside approval.
- [ ] Export artifacts have copy registries, recipients, retention, and disposition methods.
- [ ] **File deletion, `git rm`, and `compose down`** are never treated as verified global erasure.
- [ ] Backup restores/replays apply the current deletion/label/ACL ledger.
- [ ] Data subject deletions/corrections propagate to in-scope derived local copies.
- [ ] Legal holds do not open normal developer access.
- [ ] Offboarding covers credential revocation, device/workspace copy review, and ownership.
- [ ] Negative tests cover prod datasource fallback, wrong tenant, leaked secrets, and synced dumps.
- [ ] Negative tests cover Docker residues, log bodies, AI uploads, and stale backups.
- [ ] Positive tests confirm synthetic workflows still resolve bugs/tasks.
- [ ] Metrics include unknown/legacy/shadow workflows in the denominator.
- [ ] KPIs report **verified cleanup, pending, and residual/unknown** separately.
- [ ] Reviews trigger on schema field additions, new tools/providers/backups/CI runners, or environment changes.
- [ ] Exceptions record owner/approver, expiry, exact purpose, and verification evidence.
- [ ] Never claim all copies are deleted when external/provider evidence is incomplete.

## 40. Summary: developer productivity does not require raw production data by default

**Local developer data** is part of the data lifecycle. Data can start from a small debugging task and spread across **workspaces, Docker, DB WAL, IDE history, terminals, Git/CI, logs, screenshots, AI tools, cloud sync, and backups**. Protecting the development environment therefore requires **inventory, classification/category, purpose, source-side minimization, managed devices, approved recipients, retention, and cleanup evidence**—not merely disk encryption or a `.gitignore` file.

A strong strategy builds a **golden synthetic data path** so developers can still test schemas, Unicode, edge cases, concurrency, multi-tenancy, and performance. When synthetic data falls short, prioritize **remote in-place restricted diagnostics**; copy a real subset only after **owner approval, exact fields/rows, source-side transformation, linkability review, timebox, and copy inventory**. Every exception must carry a **termination plan and access limits** from the moment of release.

**Key takeaway:** **Do not download raw production data to a laptop just because local tools debug faster.** **Build high-quality synthetic data, minimize at the source, classify every copy, and govern recipients/tools.** For any real data authorized for handling, **protect IDEs, logs, Git, CI, Docker volumes, AI prompts, caches, backups, and offboarding**, then verify disposition **per surface with evidence**. Not seeing a file anymore does not mean the data has been deleted everywhere.
