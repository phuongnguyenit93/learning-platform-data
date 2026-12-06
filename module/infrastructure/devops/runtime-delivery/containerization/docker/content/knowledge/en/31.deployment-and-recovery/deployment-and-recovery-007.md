# Rolling Back to an Older Image and Its Limits When Data or Configuration Has Changed

Suppose a newly deployed `app:v2` fails while the earlier `app:v1` worked well. In Docker, you can stop the new container and recreate one from `v1`, run `docker compose up` with the older image reference, or tell Swarm to roll back the service spec. However, if `v2` **changed the database schema, wrote data in a new format, rotated secrets, altered network/config settings, or emitted external messages**, reverting to image `v1` **does not undo** those changes. At worst, `v1` fails to start, misreads data, or starts up and silently corrupts the new state.

This lesson belongs to the **Deployment and Recovery** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, connecting Docker Engine, images/containers, volumes, Dockerfile, BuildKit, Compose, resource management, and supply-chain security to real-world release operations. Its direct focus is **rolling back to an older image and its limits when data or configuration has changed**: bounding rollback scope, tracing immutable images, designing compatibility pre-deploy, choosing among rollback, forward-fix, and data restore, and verifying safety after switching versions.

**Learning objectives:** after completing this lesson, you will be able to:

1. Distinguish **image rollback**, **container recreation**, **Compose project updates**, **Swarm service rollbacks**, **database restores**, and **application state recovery**.
2. Explain why the `latest` tag cannot reliably identify an older artifact; use image digests, commit/build IDs, and supply-chain evidence.
3. Predict which changes **are not reverted** when selecting an older image: named/bind volumes, DB migrations, queues, object storage, secrets, configs, networks, and external systems.
4. Design **expand–migrate–contract** migrations, backward/forward compatibility, feature flags, and rollback windows.
5. Decide among **image rollback, roll-forward, data restore, PITR, or failover** based on impact, RPO/RTO, and consistency.
6. Run a self-contained Docker lab: launch `v1`, clone state, upgrade to `v2`, intentionally change schema, prove image-only rollback fails, and test recovery onto a **new volume** without overwriting live state.
7. Write pre-/post-release runbooks, monitor metrics/logs, and prevent cleanup commands from destroying evidence or real data.

> **Safety boundary:** Commands using `docker stop/rm` in this lesson must only target **lab-named containers you created yourself**. Never run `docker volume rm`, `docker compose down -v`, `docker system prune`, overwrite restores, database rollbacks, or production image changes solely for illustration. Production examples are **reference runbooks and syntax**, never invitations to execute against customer-serving systems.

## 1. A Release Involves Multiple Kinds of State, Not Just the Image

Conceptual model:

```mermaid
flowchart LR
    SRC["Source commit + CI build"] --> IMG["OCI image / digest"]
    IMG --> CTR["Container process"]
    CFG["Environment, configs, secrets"] --> CTR
    VOL["Named / bind volumes"] <--> CTR
    DB["External database / schema"] <--> CTR
    QUEUE["Queues + events + consumers"] <--> CTR
    EXT["Object store / third-party APIs"] <--> CTR
    ORCH["Compose / Swarm / rollout policy"] --> CTR
```

A running container can be represented as a **tuple**:

\[
\text{RuntimeRelease} =
(\text{ImageDigest}, \text{ConfigVersion}, \text{SecretRefs},
\text{DataSchema}, \text{ExternalState}, \text{DeploymentSpec})
\]

This is a **mental model**, not a real Docker API object. When you revert **only** `ImageDigest`, the remaining elements **usually stay unchanged**. Consequently, a "successful rollback" at the orchestrator layer does not necessarily mean "the service recovered successfully."

### 1.1. Three Outcome Layers Often Conflated

| Layer | Core Question | Verification Method |
| --- | --- | --- |
| **Artifact** | Exact old image, matching platform and provenance? | Immutable digest, release registry, image ID, build/run records |
| **Runtime** | Container/service running that image with which config? | `docker inspect`, Compose/Swarm desired state, config refs |
| **Business** | Data intact and requests/queues/DB operating properly? | External probes, DB constraints, business metrics, reconciliation |

**`docker ps` showing `Up` or Swarm reporting `3/3`** supports only part of the Runtime layer. It **does not prove** the Business layer has recovered.

### 1.2. A Sequence That Causes Rollback Failure

```text
09:00  Release v1: image digest D1; database schema S1
09:10  Database snapshot at S1 (RPO = snapshot timestamp)
09:15  Deploy v2: image digest D2; schema migration S1 -> S2
09:20  v2 writes 5,000 orders under schema S2 and fires webhooks
09:30  Healthcheck fails; operator wants to revert to D1
09:31  Container v1 starts from image D1
09:32  v1 cannot read schema S2; healthcheck returns 503

Outcome: image rollback executed,
         yet service/data rollback did not succeed
```

Restoring the `09:10` database snapshot so `v1` can read it **could erase 5,000 orders since 09:20** unless consistent replay/reconciliation exists. If webhooks already fired, restoring the DB also **cannot undo** external side effects at partner systems.

## 2. Docker Images Are Immutable by Digest, While Tags Can Move

A Docker image comprises an image configuration and layers identified by content digests; OCI manifests/indexes use digests to reference published content. **Tags** like `app:v1` or `app:stable` are human-facing pointers that a registry/publisher can **reassign**.

| Identifier | Example | When Is It Sufficient for Rollback? |
| --- | --- | --- |
| `:latest` | `registry.example/app:latest` | **Insufficient**; mutable tag, lacks reliable revision |
| Semver tag | `app:2.3.1` | Readable; trustworthy only if registry enforces tag immutability |
| Commit-based tag | `app:git-a1b2c3d` | Better traceability, yet tags can still be overwritten |
| Image digest | `app@sha256:<digest>` | Binds exact artifact; verify matching registry/index/platform |
| Container image ID | `sha256:...` from `docker inspect` | Identifies image in local daemon; **not always registry manifest digest** |
| Release record | Commit, build run, digest, config, migrations | Needed to verify **full system state** during recovery |

### 2.1. Why Checking Out an Old Commit and Rebuilding Is Insufficient

Two builds from the same Dockerfile and source can yield different outputs because:

- `FROM base:tag` resolves to a newer base digest.
- Package managers pull newer dependencies if not hash-locked.
- BuildKit, compiler, runtime, or toolchain versions changed.
- Timestamps, code generation, build args, or external downloads shifted.
- Platform architecture differs (`linux/amd64` vs. `linux/arm64`).

Running `git checkout OLD_COMMIT && docker build ...` **rebuilds old code**, without guaranteeing the **exact bytes previously running**. During an urgent rollback, selecting the **previously published and verified image digest** introduces far fewer variables, leaving source rebuilds/reproducibility audits as secondary checks.

### 2.2. Managing Artifact Identity in Releases

```text
release_id: release-2026-11-30-a
source_repository: organization/service
source_commit: <full reviewed git SHA>
build_run_id: <trusted CI run ID>
registry_reference: registry.example.invalid/organization/service
image_index_digest: sha256:<actual digest>
platform: linux/amd64
runtime_config_revision: config-42
secrets_rotation_epoch: keyset-7
schema_revision: 23
db_backup_or_pitr_bookmark: <verified recoverable point>
deployment_spec_revision: deploy-18
rollback_eligibility: <approved / conditional / blocked>
```

This is an **illustrative schema** with no real credentials; `example.invalid` and placeholders are not real registries. Releases often target multiple platforms: verify both the **image index** digest and platform-specific manifests during multi-arch rollbacks.

### 2.3. Read-Only Checks

```bash
# On an authorized Docker context:
docker context show
docker image ls --digests
docker image inspect IMAGE_REF \
  --format 'id={{.Id}} tags={{json .RepoTags}} digests={{json .RepoDigests}}'

docker container inspect CONTAINER_NAME \
  --format 'config_image={{.Config.Image}} image_id={{.Image}} created={{.Created}}'
```

`IMAGE_REF` and `CONTAINER_NAME` are placeholders to replace with authorized targets. `.RepoDigests` can be empty for locally built images never pushed/pulled from a registry. **Never conclude "empty RepoDigests means fake image,"** and never confuse local image IDs with published manifest/index digests.

### 2.4. The Old Image Must Still Exist and Be Pullable

A rollback plan is useless if the registry garbage-collected the digest, pull credentials expired, signature policy blocks the old image, or workers on another platform lack a matching manifest. Maintain a retention policy for **enough prior releases**, replicate/mirror registries as needed, and periodically test **pulling by exact digest** in suitable environments.

**Never lower supply-chain security standards just to roll back:** an older image may have a critical CVE, revoked signer, or deprecated base image. Reusing an old artifact must weigh outage impact against security risk, backed by explicit time-bound exceptions/approvals.

## 3. Image Rollback Replaces the Container Process, Not "Turns Back Time"

Container runtimes stack **read-only image lower layers** beneath a container-specific writable layer and attached volumes/bind mounts. Recreating a container from an older image:

```mermaid
flowchart TD
    V2["App v2 container<br/>image D2"] --> W2["Writable container layer v2"]
    V2 --> DATA["Named volume /data<br/>schema S2, new records"]
    V2 --> EXT["Database/queue/object store<br/>external side effects"]
    CHANGE["Rollback: stop/remove v2; create v1"] --> V1["App v1 container<br/>image D1"]
    V1 --> W1["NEW writable container layer"]
    V1 --> DATA
    V1 --> EXT
```

### 3.1. What Changes and What Does Not

| Component | When Reverting to Old Image | Notes |
| --- | --- | --- |
| Read-only image layers | **Replaced by old image layers** | Provided the exact digest is pulled |
| Container PID/process state | **New process**, barring specialized checkpointing outside normal rollbacks | Connections/RAM/in-flight requests are lost |
| Container writable layer | Typically **recreated fresh** | Files kept only in the old writable layer are lost unless backed up |
| Named Docker volume | **Unchanged by image swap** | State S2 persists if mounting the same volume |
| Bind-mounted host directory | **Unchanged** | Host files remain as modified |
| External SQL/NoSQL database | **Not automatically rolled back** | Schemas, rows, migrations, and transactions persist |
| Queue/stream offsets | **Not automatically rolled back** | Messages may remain ACKed or emitted |
| Object store | **Not automatically rolled back** | External files and metadata stay new |
| Application feature flags | **Not automatically rolled back** | Config/flag stores live separately |
| Compose env/secrets/config | Changes only if you select the matching old revision | Swapping images does not revert config revisions |
| Network/ports/reverse proxy | May persist or require recreation | Verify routing, certs, and ingress |
| Registry tag | Not necessarily changed | Runtimes may still hold previously pulled images |

### 3.2. Why the Container Writable Layer Is a Dangerous Place for Data

If an app writes `/app/database.sqlite` inside its container writable layer without mounting a volume, recreating the container via `docker rm` or `compose up --force-recreate` **destroys the data**. Volumes/bind mounts decouple persistence from container lifecycles, yet **do not create automatic snapshots or backups**.

### 3.3. `docker restart` Does Not Swap Images

```bash
docker restart CONTAINER_NAME
```

This **restarts the existing container's process** using the image and config bound when it was created. It **does not pull an old tag or turn a `v2` container into `v1`**. Changing the image requires **creating a new container** or letting an orchestrator reconcile tasks from the updated spec.

### 3.4. Never Delete Volumes Just to Swap Images

`docker compose down -v` or `docker volume rm` can delete associated volumes and erase data. Never run them as part of a routine image rollback. **Explicitly catalog which project, external, or named volumes exist**, with an independent data recovery plan before any teardown.

## 4. Rollback on a Single Docker Engine: Container Recreation

On a single Docker Engine, you can keep **both `v1` and `v2` images** locally or in a registry and recreate containers from the chosen version. You must consistently manage **image reference, container creation flags, port mappings, volumes, secrets, restart policy, networks, and resource limits**.

### 4.1. A Substantive Rollback Plan

```text
Before release:
  Record exact image digest D1 + config C1 + schema/data S1
  Verify registry retention, backups, and rollback compatibility

Deploy v2:
  Pull D2, verify signature/policy
  Stop/drain v1 per availability strategy
  Create v2 with C2 + volumes
  Run smoke/readiness/business checks

When v2 fails:
  Assess whether S2/C2 can be safely read/written by v1
  If yes: deploy D1 with compatible config, keeping current volumes attached
  If no: execute planned forward-fix or data recovery
  Verify data and live traffic, not just container "Up"
```

### 4.2. Illustrative Syntax (Never Run on Live Systems Without a Runbook)

```bash
# ASSUMES: old/new refs were verified by the release pipeline.
# Do not run verbatim: MY_APP, MY_PORT, and IMAGE_DIGEST are placeholders.
docker image inspect IMAGE_DIGEST_OLD
docker container inspect MY_APP \
  --format 'image={{.Config.Image}} image_id={{.Image}}'

# Container replacement must execute only after
# draining, backup, approval, and exact MY_APP scope confirmation.
# docker stop MY_APP
# docker rm MY_APP
# docker run -d --name MY_APP \
#   --mount type=volume,source=MY_DATA,target=/app/data \
#   --publish 127.0.0.1:MY_PORT:8080 \
#   IMAGE_DIGEST_OLD
```

The `docker run` snippet **is intentionally incomplete** for production: it omits user/security options, env/secrets, networks, healthchecks, restart policies, and resource limits. **Never grab a command from shell history and treat it as a safe rollback.** Store version-controlled container/service specifications.

### 4.3. Old Image Does Not Mean Same Container ID

After container recreation, container ID, PID, and writable layer all change. The **logical service name** or container name may stay identical if you remove the old object and recreate it. Tag metrics with **release/image digest, instance ID, and schema version** so nobody mistakes "same service name" for "unchanged process."

### 4.4. When Is Image-Only Rollback Viable?

Favorable preconditions:

- `v2` introduced a logic bug **without breaking data formats**.
- Any DB schema additions **only added columns/tables** that `v1` safely ignores/populates.
- Old or compatible configs/secrets remain valid per policy.
- Events/protocols emitted by `v2` do not break `v1`.
- Load balancer, session, and migration routing strategies are ready.

Even when all hold, measure **readiness, error rates, and business invariants** post-rollback. Never declare success just because the container has a PID.

## 5. Docker Compose: Reverting Image Revision While Volumes Stay Current

Compose manages a **project** of service definitions, env, networks, and volumes. Reverting `services.api.image` from `v2` back to `v1` and running `docker compose up -d` makes Compose **recreate the service container**, while persistent volumes **do not revert to pre-release snapshots**.

### 5.1. Illustrative Compose File Decoupling Image Ref from YAML

```yaml
# compose.yaml — reference model for an authorized Docker Engine.
name: rollback-demo

services:
  api:
    image: ${APP_IMAGE:?Must select approved immutable image reference}
    environment:
      APP_CONFIG_VERSION: ${APP_CONFIG_VERSION:?Set compatible config version}
      DATA_SCHEMA_EXPECTED: ${DATA_SCHEMA_EXPECTED:?Set expected schema}
    ports:
      - "127.0.0.1:18097:8080"
    volumes:
      - appdata:/data
    restart: unless-stopped

volumes:
  appdata:
```

`APP_IMAGE` comes from release records, preferring a verified registry digest over `latest`. Config/schema vars are **illustrative intent**; the app itself must read and enforce them. `appdata` survives recreation unless explicitly deleted. Use a distinct project name and check real host volume ownership.

### 5.2. Read-Only Checks Before Changing the Image

```bash
# Read-only, targeting your own project:
docker compose config
docker compose images
docker compose ps -a
docker compose config --services
```

`docker compose config` prints the resolved/interpolated model and can **expose env vars, mount paths, or secrets if placed in YAML**, so never paste raw output into public tickets. Record project name, image digest/ID, volumes, networks, and config commit before changing anything.

### 5.3. Controlled Change Pattern

For a version-controlled Compose project with a trusted deployment pipeline:

1. Resolve `APP_IMAGE` for `v1` via its **approved digest** and compatible config refs.
2. Check current migration/state revision. If `v1` is incompatible with current state, **do not run `up`**.
3. Validate the interpolated model and env sources: `docker compose config -q`.
4. Execute rollback per traffic/maintenance strategy: `docker compose up -d --no-deps api` in the right project **when policy and dependencies permit**.
5. Verify container image ID, app readiness, DB/data invariants, and client errors.
6. Retain release/trace records and keep `v2` rollback/forward artifacts in case you must roll forward.

`--no-deps` avoids recreating dependent services, **not guaranteeing those dependencies are healthy or compatible**. If tags are mutable, Compose may need an explicit pull; prefer exact digests to remove ambiguity.

### 5.4. Commands with Distinct Meanings

| Command | Meaning | Restores Data/Config? |
| --- | --- | --- |
| `docker compose restart api` | Restarts existing container | **No**, nor does it revert image to `v1` |
| `docker compose up -d api` | Creates/recreates per current Compose model | **No** volume restoration |
| `docker compose up -d --force-recreate api` | Forces recreate even if config/image unchanged | **No**; can cause downtime |
| `docker compose pull api` | Pulls image referenced in config | **No** container change |
| `docker compose down` | Stops/removes project containers and networks in scope | **No** image/data rollback |
| `docker compose down -v` | Can delete project named/anonymous volumes per semantics | **Data loss risk**; never use as rollback |

Specifically, **Compose provides no database undo history like version control**. Rollbacks require storing the **Git revision of Compose config plus image digest**, rather than expecting a Git-style `docker compose rollback`.

### 5.5. Avoid Uncontrolled `.env` Edits

Compose interpolation relies on shell env, `.env`, and selected config files. Image `D1` might expect `FEATURE_MODE=legacy`, yet an operator swaps only `APP_IMAGE` while leaving `FEATURE_MODE=new` or a rotated `JWT_KEY_ID`, breaking `v1`. Bundle **config refs/feature flags** inside release records and verify compatibility—never copy insecure plaintext secrets from obsolete releases.

## 6. Swarm Service Rollback: Orchestration Only Tracks the Service Spec

Docker Swarm maintains service specifications and provides **rolling updates, update failure policies, and service-level rollbacks**. It can revert a service to its **previous task specification** and recreate tasks accordingly. However, **Swarm never snapshots or reverses volume/database migrations**, nor can it recall already-processed messages.

### 6.1. Sample Update Policy

```yaml
# Sample Stack file (legacy version 3 style for Swarm).
version: "3.8"
services:
  api:
    image: registry.example.invalid/team/api:release-2
    deploy:
      replicas: 3
      update_config:
        parallelism: 1
        delay: 10s
        monitor: 30s
        failure_action: rollback
      rollback_config:
        parallelism: 1
        delay: 10s
      restart_policy:
        condition: on-failure
```

`registry.example.invalid` is a **non-pullable placeholder** for reading config syntax, not real deployment. Real releases must use signed/verified digests pullable by worker nodes. Update policies govern batch pacing and task-failure actions, **not business/data migration transactions**.

### 6.2. Read-Only Observations on a Swarm Manager

```bash
docker service ls
docker service ps --no-trunc API_SERVICE
docker service inspect --pretty API_SERVICE
docker service inspect API_SERVICE --format '{{json .UpdateStatus}}'
```

`API_SERVICE` is a placeholder. `UpdateStatus` may be absent before any update. `Running` tasks indicate container runtime status, not necessarily API readiness or data compatibility.

### 6.3. Rolling Back Service Spec Does Not Roll Back Data

```bash
# REFERENCE SYNTAX; never run on an unauthorized cluster:
# docker service rollback API_SERVICE

# Or under release governance, update explicitly to the old approved digest:
# docker service update --image REGISTRY/APP@sha256:ACTUAL_DIGEST API_SERVICE
```

Before running on a real cluster, verify Docker CLI version, service history, and update policies. Triggering automatic rollback reverts **the service's desired spec to its prior spec** within Swarm's control plane. **Database revision S2, queue offsets, and external secrets do not revert.**

### 6.4. Distinguishing `rollback` from `rollback_config`

`deploy.update_config.failure_action: rollback` instructs Swarm to roll back **when an update fails Swarm's monitored criteria**. `rollback_config` configures **how Swarm rolls back to the old spec**, not SQL rollbacks or volume restores. If the app returns HTTP 200 with **wrong business data**, Swarm will not catch it; rely on external signals and manual/automated decision gates.

### 6.5. Never Assume Every Node Holds the Old Data

During rollback, the Swarm scheduler may place tasks on different nodes. If data lives in a **node-local Docker volume**, the new task may see a same-named volume **with completely different bytes**. Reverting to `D1` while landing on wrong storage worsens the incident. Validate volume drivers, placement constraints, DB replication, and restore paths independently.

## 7. Database Migrations Frequently Block Image Rollback

Apps do not read code alone; they depend on a **data contract** covering table/column names, types, constraints, enums, indexes, JSON shapes, stored procedures, and domain assumptions. Image `v1` may expect schema `S1`, while `v2` migrated the database to `S2`.

### 7.1. High-Risk Changes

| Change in `v2` | What `v1` May Encounter After Rollback |
| --- | --- |
| Rename/drop a column `v1` still queries | Query fails with `column does not exist` or missing data |
| Convert `text` column to `jsonb`/`integer` | Incompatible parsing or queries |
| Change enum/status values | `v1` fails to recognize new states and misbranches |
| Add `NOT NULL` or unique constraints | `v1` omits field and hits insert/update errors |
| Change primary keys or key encodings | `v1` mis-lookups or fails to decode keys |
| Change JSON from `{"count": 7}` to `{"metrics":{"count":7}}` | `v1` decoder rejects or misreads payload |
| Normalize/split a table | Legacy queries/joins break; migration may lose old shape |
| Re-encrypt data with a new key | `v1` lacks decryption code/key |
| Change default timezone/currency/units | `v1` runs yet computes wrong business results |
| Drop large indexes / alter query plans | `v1` runs yet latency breaches SLO |
| Irreversible row backfills/cleanups | No safe inverse operation exists |

**Compatibility is behavioral, not just SQL syntax.** Even if `v1` queries succeed, `v1` logic can break when `v2` introduced new enums or protocols.

### 7.2. Reverse Compatibility Matrix

Let `App(v)` represent code version `v` and `Data(S)` represent schema/data state `S`:

| Application | Schema S1 | Schema S2 |
| --- | --- | --- |
| App v1 | **Tested** pre-release | **Must be tested** before permitting rollback |
| App v2 | **Should be supported during transition** | Target post-migration state |

In rolling deployments, **`v1` and `v2` overlap** across replicas. Thus `S2` must not only fit `v2`, it must stay **compatible with `v1` throughout the rollback window** if image rollback is expected to work. If `S2` breaks `v1`, **block image-only rollback** unless a dedicated data recovery/reconciliation plan exists.

### 7.3. Example of Compatibility-Breaking SQL

`v1` reads:

```sql
SELECT id, full_name FROM customers WHERE id = 101;
```

`v2` immediately executes:

```sql
-- COMPATIBILITY-BREAKING ILLUSTRATION; DO NOT run on real databases.
ALTER TABLE customers RENAME COLUMN full_name TO display_name;
```

Reverting to `v1` immediately breaks every `full_name` query. On real databases, depending on engine and DDL transaction semantics, it can also lock tables, cause downtime, or break other consumers. Never treat demo migrations as production schema guidance.

### 7.4. Risks of Automated "Down Migrations"

An up-migration can be **irreversible** if it:

- Merged or discarded information across fields.
- Replaced values with hashes or non-reversible encryption.
- Deleted rows, columns, or objects still needed by the old version.
- Recorded post-migration data with no representation in the old schema.
- Mutated external state or emitted events.

Even if a `down.sql` script exists, running it can wipe newly created data or lock tables. **Never run down migrations automatically during image rollbacks** unless tested on representative data with snapshots/PITR and a reconciliation plan.

### 7.5. Schema Migrations Are Not Image Builds

Never embed database schema changes inside Dockerfile `RUN` instructions expecting image rollback to undo them. `RUN` executes **at build time** and must never touch production databases; manage migrations as a **separate release step** with explicit identity, permissions, version/checkpoints, idempotency, and rollback/forward-fix plans.

## 8. Expand–Migrate–Contract: Designing So Image Rollback Can Succeed

Instead of breaking the schema in the same deploy, use a **multi-release** transition with a window where `v1` and `v2` coexist safely.

```mermaid
flowchart LR
    S1["S1: full_name only"] --> EXP["Expand S1+: add nullable display_name"]
    EXP --> CODE["Bridge app reads both<br/>dual-write or fallback"]
    CODE --> BACK["Backfill + verify"]
    BACK --> SWITCH["New app reads display_name<br/>keeps fallback"]
    SWITCH --> GATE{"Rollback window closed?<br/>Old writers gone?"}
    GATE -->|Not yet| CODE
    GATE -->|Yes| CONTRACT["Contract: retire full_name<br/>drop after approval"]
```

### 8.1. Phase A — Expand

Add new structures **without removing legacy ones**:

```sql
-- PostgreSQL example, syntax illustration only.
ALTER TABLE customers
ADD COLUMN display_name TEXT;
```

`v1` keeps reading `full_name`; new code reads/writes `display_name` with a fallback. Still evaluate lock impact, disk, indexes, and migration runtime per DB/version/table size.

### 8.2. Phase B — Run Dual-Compatible Code

- A **bridge release** reads the old column if the new one is null, then adopts new data.
- On writes, **dual-write** both fields within a transaction, handling errors to prevent drift.
- Backfill historical data in controlled batches; **measure remaining unmigrated rows** and consistency.
- While `v1` still runs during rollout, `v1` writes only the legacy column—new code must handle that.

### 8.3. Phase C — Switch Reads

Once backfilled data is verified complete, flip reads to `display_name` via a feature flag/config. Throughout the **rollback window**, retain the old column and fallback/dual-write paths without dropping them. If `v2` fails, you can revert to the bridge/`v1` image **without restoring the DB** once compatibility tests prove it safe.

### 8.4. Phase D — Contract Only After Rollback Needs End

Drop `full_name` only when:

1. No old app, worker, or consumer versions still reference it.
2. Rollback policy has shifted to **forward-fix or DB restore** if deep reversal is needed.
3. Backfills and consistency checks passed.
4. Verified backups/PITR and change approvals exist.
5. Downstream analytics, reporting, ETL, and CDC consumers have updated.

**Never ship schema contraction in the very first feature release** while expecting instant image rollback.

### 8.5. Two-Way Compatibility Is Not Always Achievable

Some changes cannot let both versions share state safely: major domain rule shifts, brand-new data models, wire-breaking protocols, encryption key retirement, or lossy migrations. Declare those releases **not image-rollback-safe**, using maintenance windows, isolated blue–green data, pre-change snapshots, and explicit recovery choices.

## 9. Backups, Snapshots, PITR, and the Cost of Data Loss

Image rollback and database restoration solve **two distinct problems**:

- **Image rollback:** restores known code/behavior; **does not revert data**.
- **Snapshot/backup restore:** rewinds data to a checkpoint; can erase all writes afterward.
- **Point-in-time recovery (PITR):** recovers up to a supported time via backup + WAL/binlog/journal; **does not reconcile external side effects**.
- **Forward-fix:** ships patched code/migrations compatible with current state, preserving post-release data.
- **Failover:** shifts traffic/workload to another instance/region; consistency depends on replication.

### 9.1. RPO and RTO Differ

**RPO (Recovery Point Objective):** acceptable data loss, measured as the gap between the restored point and incident time. **RTO (Recovery Time Objective):** target time to restore service to an acceptable operating level.

Example:

```text
Snapshot:      09:10
Release v2:    09:15
Incident:      09:30
Restore:       09:10

Data gap requiring reconciliation: ~20 minutes
App may come back online in 5 minutes,
yet how those 20 minutes of data are handled is a separate question.
```

Never claim `RPO = 0` just because daily backups or DB replication exist. Synchronous replication still **replicates logical bugs and accidental deletes**; combine backups/PITR with restore drills.

### 9.2. Never Back Up a Live Database with Blind `cp`

Copying filesystem files of a running database from a named volume yields **inconsistent backups** while files, WAL, and checkpoints mutate. For PostgreSQL, MySQL, MongoDB, etc., use engine-supported backup/snapshot tools with quiesce/transactional consistency/PITR. **Never run `tar -czf /var/lib/docker/volumes/...` as a production database backup recipe.**

### 9.3. Restore to an Isolated Clone Before Deciding

If data reached `S2` and `v1` cannot read it:

1. Preserve the current `S2` copy untouched and collect evidence.
2. Restore a **clone onto a new volume/DB instance**, never overwriting `S2` before approval.
3. Verify checksums/logs, `S1` schema, business data, and whether `v1` runs cleanly against it.
4. Identify **transactions/events between snapshot and incident** and how to replay/reconcile without double-charging or double-notifying.
5. Only after RPO/RTO sign-off should traffic cut over per change plan.

A tested clone restore **is not yet production recovery** until identity, privacy/PII, DNS/ports, access policies, and external integration side effects are resolved.

### 9.4. Test Backups Periodically

Retention, encryption, access controls, restore throughput, off-site copies, checksums/integrity, PITR checkpoints, and simulations must all be tested. A green CI/backup job log does not prove a backup can **restore and satisfy business invariants**.

## 10. Configuration, Secrets, and Infrastructure Changes Do Not Revert with the Image

The application image is just one input; **runtime-injected values** evolve independently:

| Configuration Type | What `v2` Changed | How Reverting to `v1` Can Break |
| --- | --- | --- |
| Environment variables | `API_MODE=v2` or renamed `DB_URL` | `v1` ignores or fails to parse new values |
| Compose/Stack YAML | Altered command, port, network, healthcheck | `v1` runs on the wrong port or stays unhealthy |
| Bind-mounted config file | New YAML/JSON config format | `v1` fails to parse or falls back dangerously |
| Secrets | Rotated username/password/token | `v1` uses obsolete credentials/algorithms and fails auth |
| JWT signing key | Issued tokens under new key/algorithm | `v1` rejects active user sessions |
| Encryption keys | Encrypted new rows under key `K2` | `v1` knows only `K1` and cannot decrypt |
| TLS cert/CA bundle | Updated trust anchors | `v1` rejects peer certs or hits expiry |
| External endpoints | `v2` API requires new headers/protocol | `v1` sends incompatible requests |
| Network/security policy | Changed ports, networks, ACLs | Container is `Up` while traffic is blocked |
| Feature flags | Enabled new schemas/events per tenant | `v1` cannot handle newly created state |

### 10.1. Never "Restore an Old Secret" at the Expense of Security

If a secret rotated because of compromise or revocation, reverting to `v1` may break auth. **Never re-enable a revoked key** solely for compatibility. Instead:

- Check whether `v1` supports the new keyset.
- Design a **dual-verification / key-rotation overlap window** when policy allows rather than hard-cutting keys with no bridge.
- Release a **compatibility hotfix** (`v1.1`) that validates the new key while keeping legacy logic.
- If image rollback is blocked, **roll forward** with a patched release closing the defect.

Record **secret references/version IDs** in release records, **never plaintext**. That preserves config traceability without leaking tokens.

### 10.2. Versioning Configuration Alongside Code

A release record should bind:

```text
app:
  image: digest D1
  config_spec: git commit C1
  env_schema: schema E1
  secret_references: K1 + K2 overlap (if approved)
  database_schema: S1 or compatible S2
  external_api_contract: A1
  feature_flags: snapshot/revision F1
```

This is a conceptual schema, not a live deployment file. **Never blindly revert every value to `C1`/`K1`** if infrastructure or security updates demand the newer values. Maintain a compatibility matrix mapping allowed combinations of code, configs, keys, and schemas.

### 10.3. External ConfigMaps/Secrets Also Require Consideration

Across orchestrators, configs/secrets can be dynamically reloaded or immutable. In Docker Compose/Swarm, containers often require **recreation** to pick up env changes, while Swarm config/secret objects carry their own lifecycle and permissions. **Never assume editing a host file/env immediately updates environment variables inside an already running process.**

### 10.4. When Networking Changes Alongside a Release

An older image might listen on `8080`, while Compose `v2` publishes `8443` or changes the healthcheck path. Reverting to `D1` while keeping `v2` ports/ingress breaks healthchecks. Verify **service contracts with load balancers, reverse proxies, DNS, firewalls, network aliases, and published ports**, not just image tags.

## 11. Message Queues, External APIs, and Side Effects Cannot Be Undone by Image

`v2` may already have:

- Sent payment requests, emails, SMS, or partner webhooks.
- Acknowledged queue messages or committed stream offsets.
- Written objects to S3-compatible storage or CDNs.
- Emitted `v2`-schema events that `v1` consumers cannot parse.
- Executed scheduled jobs, batch ETLs, or destructive cleanups.
- Changed idempotency key formats or business ID generators.

Once `v1` restarts, **none of those external effects vanish**. If `v1` consumes from a new offset or retries without matching idempotency, it risks **duplicate processing, dropped events, or corrupted transactions**.

### 11.1. Event Schema Compatibility

| Event Payload Change in `v2` | Risk When Rolling Back Consumers/Producers |
| --- | --- |
| Add optional field, consumers ignore unknowns | Often compatible if schema/policy permits |
| Rename/drop required field | `v1` consumer fails to parse |
| Change numeric/string/enum type | `v1` consumer misprocesses or dead-letters |
| Change meaning of `order.status` | Silent business errors despite clean parsing |
| Change idempotency key format | Duplicate processing on retries/replays |
| Change event topic or partition key | Old consumers miss ordering or scope |

### 11.2. Transactional Outbox and Idempotency Patterns

**Transactional outbox** records business state and event intent in one DB transaction (when supported), with a worker publishing afterward. **Idempotent consumers** deduplicate by event/request ID to avoid repeated side effects on retry/replay. Neither creates **automatic rollback**, yet both make incident reconciliation vastly safer when recovering state or replaying events.

### 11.3. Freezing Writes Is a Business Decision

When a buggy release corrupts data, you may need to pause **writes, queue consumers, or schedulers** to stop further damage. Because blocking all writes impacts customers and grows queue lag, SRE, product, and DB owners must jointly decide based on SLA/RPO, with clean draining and resumption procedures.

### 11.4. Never Replay Events Blindly

Restoring snapshot `S1` and replaying post-snapshot events requires checking:

1. Does the event log still hold full retention and correct ordering?
2. Which idempotency keys and delivery semantics apply?
3. Did third-party side effects already happen?
4. Did business rules change between `v1` and `v2`, making replay yield different outcomes?
5. Were any events redacted/deleted under privacy policies?

Never treat "replay all messages to recover data" as safe without **double-charge / double-notification controls**.

## 12. Deciding Among Rollback, Roll Forward, Restore, or Isolation

Base the choice on **state compatibility and severity**, not simply "the last deploy broke so revert it." Decision flow:

```mermaid
flowchart TD
    INCIDENT["Release v2 causes errors"] --> TRIAGE["Measure impact, preserve evidence<br/>identify D2/C2/S2"]
    TRIAGE --> RISK{"Security compromise<br/>or data corruption?"}
    RISK -->|Yes| ISOLATE["Isolate/freeze writes if needed<br/>investigate integrity, revoke credentials"]
    RISK -->|No| COMPAT{"App v1 + current data S2/config C2<br/>tested safe?"}
    COMPAT -->|Yes| ROLLBACK["Roll back to v1 image<br/>with compatible config refs"]
    COMPAT -->|No| SAFE{"Fast forward-fix available<br/>without data loss?"}
    SAFE -->|Yes| FORWARD["Roll forward with patch<br/>using canary/gates"]
    SAFE -->|No| RECOVER["Backup/PITR/clone to evaluate<br/>reconcile side effects and RPO"]
    ISOLATE --> RECOVER
    ROLLBACK --> VERIFY["External probes + data invariants<br/>reconcile + audit"]
    FORWARD --> VERIFY
    RECOVER --> VERIFY
```

### 12.1. Decision Matrix

| State After `v2` | Usually Reasonable Path | Why |
| --- | --- | --- |
| `v2` bug, unchanged schema/data/config | Image rollback `D1` | Fewest changes and variables |
| `v2` added optional column; `v1` tested compatible with `S2` | Roll back `D1` keeping current state | No data restore needed |
| `v2` broke `v1` schema `S2`; valuable new data exists | Roll forward / compatibility fix | Preserves new data; avoids incompatible `v1` |
| `v2` severely corrupted data | Isolate/freeze, forensics, restore/PITR/reconcile | Code rollback won't repair corrupted state |
| `v2` rotated secrets after leak | Roll forward with new keyset or bridge | Never restore revoked credentials |
| `v2` emitted external side effects | Reconcile/compensate with idempotency | Image/DB restore won't undo third parties |
| `v2` changed Compose/ingress config | Roll back config with compatibility checks | `D1` image alone won't fix networking/contracts |
| Registry deleted/revoked `D1` | Pick another approved artifact or verified rebuild | Never weaken security policy for an old tag |
| `v2` ran destructive migration | Evaluate restore/forward-fix; block image rollback | Down migrations risk further data loss |

### 12.2. When to "Stop the Line"?

If the app is writing corrupt data or risking duplicate financial transactions, you may need to:

- Flip off the offending feature flag or disable **one specific write path**.
- Pause the queue consumer/worker job creating bad state.
- Switch to read-only mode or fail over to a healthy instance.
- Isolate the buggy deployment endpoint to halt further bad mutations.

Every measure has trade-offs and needs an owner, runbook, and impact check. **Never blindly shut down the DB or delete volumes** simply because an incident occurred.

### 12.3. A Rollback Window Is an Engineering Commitment

An organization can define windows explicitly:

```text
Window A: right after v2 deploy, schema S2 remains v1-compatible
          -> D1 rollback allowed for X minutes/hours per SLO

Window B: readers/writers switched to new data structures
          -> D1 rollback allowed only if compatibility tests pass

Window C: legacy schema dropped / mandatory key rotated
          -> D1 BLOCKED; use forward-fix or data recovery
```

Never pick `X` arbitrarily; base it on retention, traffic, data conversion rates, business impact, release architecture, and true reversibility. **Document and communicate when the rollback window closes** so operators never blindly grab an obsolete tag.

## 13. Designing Deployments to Roll Back Without Breaking State

The best rollbacks are **designed before release**, not invented mid-incident.

### 13.1. Release Manifest as the Recovery Contract

Record at minimum:

| Field | Why It Is Needed |
| --- | --- |
| Source repo + full commit SHA | Identifies exact reviewed code |
| Build run/builder identity | Artifact traceability and supply-chain trust |
| Registry image digest + platform | Avoids mutable tags or architecture mismatches |
| Docker Compose/Stack/CLI spec revision | Restores exact env, volumes, ports, security limits |
| Secret **references** and rotation policy | Avoids downgrading security when reverting images |
| DB schema/migration revision | Confirms whether `v1` still reads/writes `S2` |
| Config schema/feature flags | Prevents old code running with incompatible flags |
| Async event/consumer protocol version | Confirms producer/consumer compatibility |
| Verified backup/PITR checkpoint | Data recovery path if image rollback is blocked |
| Rollback eligibility, owner, expiry | Who is authorized and when rollback becomes unsafe |

If `D1` was deleted or `K1` revoked, the manifest must mark **rollback blocked** and point to an approved forward-fix/alternative artifact.

### 13.2. Pre-Deploy Compatibility Gate

In CI/CD, test beyond `v2 + S2`:

| Test | Purpose |
| --- | --- |
| `v1 + S1` (baseline) | Confirms `v1` pre-migration behavior |
| `v2 + S1` | Confirms `v2` starts safely before migration finishes |
| `v1 + S2` | **Is image-only rollback viable?** |
| `v2 + S2` | Confirms post-migration serving |
| Concurrent `v1/v2 + S2` | Rolling deploys, dual writers, mixed compatibility |
| Config/secret rollback | Does `v1` handle current configs or rotated keysets? |
| Replay/mixed-version consumers | Are event fields/offsets/idempotency compatible? |
| Restore rehearsal | Do PITR/backups preserve business invariants? |

Run tests solely on **anonymized/authorized data copies**, never copying production PII to public CI runners. Green tests do not cover every production edge case; pair with canary monitoring.

### 13.3. Progressive Delivery: Canary and Blue–Green

- **Canary:** send a small traffic slice to `D2`; watch errors, latency, business metrics, and data anomalies. Ensure `D1` can still read/write state created during the canary if you roll back.
- **Blue–green:** run two runtime version fleets and switch traffic once `v2` is ready. If both **share one DB** mutated incompatibly for `v1`, blue–green **does not rescue compatibility**.
- **Feature flags:** decouple code deployment from feature activation, reducing image rollbacks; treat flags as versioned, monitored **config state**.
- **Shadow traffic:** tests read paths safely, yet never trigger side effects like charges or emails without strict sandboxing/dry-run guards.

### 13.4. Graceful Deployment and Session Safety

When replacing containers:

1. Stop new requests via traffic draining/readiness.
2. Wait for in-flight requests up to deadline/timeout.
3. Safely drain/ACK queue jobs and save checkpoints/offsets properly.
4. Execute migrations separately with concurrency/lock controls.
5. Start the new image and wait for readiness **including data-contract checks**.
6. Shift traffic per SLO; on failure, follow the decision matrix instead of blind restarts.

**Restarting `v1` against incompatible data** can be worse than brief downtime. For financial, payment, and personal-data workloads, never treat HTTP 200 alone as sufficient to reopen traffic.

## 14. Production Rollback Runbook: Observe, Decide, Execute, Verify

These steps require **accountable owners**, not blind automation across every Docker host.

### 14.1. P0 — Triage Incident and Preserve Evidence

- Identify which instances/nodes run `D2`/`C2`/`S2`.
- Record timestamps, errors/latency, queue backlogs, write failures, and customer impact.
- Capture image digests, CI provenance, migration logs, and Docker/Compose/Swarm config revisions.
- Determine whether security compromise or data corruption occurred; if so, escalate to IR/data teams instead of merely rolling back images.
- Confirm owner, change approval, traffic-shift plan, and communications channel.

### 14.2. P1 — Freeze Damage Without Destroying State

If bad data is being written, consider toggling off a feature flag or halting a specific write path per policy. Never delete containers, volumes, or DB tables, and never run down migrations. Shift traffic off `v2` via load balancer if healthy instances exist.

### 14.3. P2 — Verify Rollback Preconditions

| Question | PASS Criteria |
| --- | --- |
| Is `D1` in the registry and validly signed? | Pullable/verifiable exact digest and platform |
| Is `D1` compatible with current schema `S2`? | Compatibility test/contract passes |
| Are `C1`/`C2` config schemas supported by `D1`? | Validated configs and feature flags |
| Are secrets/keysets still permitted? | No reintroduction of revoked keys |
| Do volumes/storage retain the right state? | Clear mount identity, driver, and data location |
| Will queue consumers/events avoid double-writes? | Clear idempotency, drain, and replay plan |
| Did `v2` create external side effects? | Reconciliation/compensation plan ready |
| Do probes distinguish runtime vs. business health? | External monitoring and data checks active |
| Are rollback owner and window confirmed? | Clear approval and scope |

If **any mandatory precondition fails**, pivot to forward-fix/data recovery. Never bypass checks just to hit a target rollback clock on paper.

### 14.4. P3 — Select Execution Branch

**Branch A: Image-only rollback valid.** Deploy `D1` with compatible runtime config, keep current data, run canary/readiness checks, watch business metrics, and expand. If a node fails or unexpected migrations appear, halt further rollback.

**Branch B: Data/config broke compatibility.** Prefer a **forward-fix**/bridge release handling current state, or prepare an isolated clone restore/PITR. Weigh data loss, side effects, RPO/RTO, and approvals before cutover.

**Branch C: Data corrupted or security compromised.** Isolate, preserve forensic evidence, rotate credentials as needed, and recover from verified backups with reconciliation—never attach a suspect volume to an old image and resume writes.

### 14.5. P4 — Post-Change Verification

- Does `Config.Image`/manifest digest on running containers/services match `D1`?
- Are process/health/readiness stable across a meaningful observation window?
- Are schema, feature flags, and secret references compatible with **zero security downgrade**?
- Do DB reads/writes, constraints, transaction counts, and business invariants pass?
- Are queue offsets/backlogs, duplicate notifications, and scheduled jobs healthy?
- Have external client errors/latency/SLOs recovered?
- Do new records written during the incident window need reconciliation?
- Which artifacts/caches/volumes/backups must be retained for root-cause analysis and postmortem?

### 14.6. P5 — Post-Incident

Document the full timeline (`D1 → D2 → S2 → decision → recovery`), classify root cause (**code/config/data/infra/integrations**), assign action items, and add **rollback compatibility tests** to CI. Never log "rollback succeeded" merely because `v1` returned HTTP 200 while data errors or duplicate queue jobs persist.

## 15. Pre-Lab Exercise: Evaluating Release Manifests

Consider three options:

```text
Candidate A
  image v1 D1; schema S1; config C1
  current data S2; D1 untested against S2

Candidate B
  bridge image D1.1; schema S1/S2; config C2
  current data S2; compatibility tests passed

Candidate C
  image v2 D2; hotfix D2.1; schema S2; config C2
  current data S2; v2.1 fixes bug, not yet smoke-tested
```

To recover quickly without losing newly written records, **Candidate A fails the rollback gate**. Candidate B offers a safer compatible rollback if tests are trustworthy and secrets/security hold. Candidate C can be an appropriate **roll-forward** once it passes smoke/canary tests and review. **No one answer fits every organization**: weigh impact, SLA, RPO/RTO, security, and test confidence.

## 16. Lab Setup: Two Images, One Data Volume, and Schema S1/S2

This lab reproduces **an image-only rollback unable to read the current schema** without needing full Postgres or MySQL. Using Python's standard library, we store a JSON file inside a Docker named volume: `v1` understands only schema 1, while `v2` understands schemas 1 and 2 and provides an endpoint to explicitly upgrade to schema 2.

**Never use this toy app in production.** The server has no authentication or TLS, does not coordinate multi-process concurrency, lacks real DB transactions/PITR, and uses unpinned lab tags. It exists solely to **teach rollback mechanics**, not production app/DB patterns.

### 16.1. Prerequisites

- Docker Engine running Linux containers on a **dedicated lab host/VM**, with permission to build images and create containers and named volumes.
- Docker Buildx or `docker build` with BuildKit, able to pull `python:3.13-alpine` and `alpine:3.23`.
- Host shell supporting Bash/POSIX commands and `curl` (on Windows Docker Desktop, WSL works, though Docker context, bind addresses, and shell quoting can differ).
- TCP loopback ports **18097** and **18098** are unused; never bind containers to public networks.
- No existing resources **owned by others** named `dr007-demo`, `dr007-clone`, volumes `dr007-data-live`, `dr007-pre-v2`, `dr007-restore-s1`, or image tags `dr007-app:v1/v2`.

**Before creating anything**, run read-only checks:

```bash
docker context show
docker version
docker buildx version

# "not found" is expected when lab names are unused.
docker container inspect dr007-demo
docker container inspect dr007-clone
docker volume inspect dr007-data-live
docker volume inspect dr007-pre-v2
docker volume inspect dr007-restore-s1
docker image inspect dr007-app:v1
docker image inspect dr007-app:v2
```

If any lab name already exists, **never delete or overwrite** it for this exercise. Pick a different prefix consistently across all commands, or stop the lab.

### 16.2. Source Directory Layout

```text
dr007-image-rollback-lab/
├── Dockerfile
├── .dockerignore
└── app.py
```

```bash
# Bash/POSIX; create in a dedicated lab workspace, not a real app directory:
mkdir -p dr007-image-rollback-lab
cd dr007-image-rollback-lab
pwd
```

### 16.3. `Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ARG APP_VERSION=v1
ENV APP_VERSION=$APP_VERSION
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY app.py /app/app.py
EXPOSE 8080
CMD ["python", "-u", "/app/app.py"]
```

Here `APP_VERSION` is strictly a **public label `v1`/`v2`**, not a token. Never pass secrets via `ARG` in real pipelines. The image uses the default user to keep lab volume permissions simple; production requires non-root UIDs, explicit ownership, immutable digests, limits, TLS/auth, and threat modeling.

### 16.4. `.dockerignore`

```dockerignore
.git
.env
*.pem
*.key
__pycache__
backups
*.log
```

Keep real credentials out of the build context. The app copies only `app.py`, avoiding `COPY . .`.

## 17. Lab 1 — Writing the Data-Contract Simulation API and Building `v1`/`v2`

Create `app.py`:

```python
import json
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


VERSION = os.environ.get("APP_VERSION", "v1")
DATA_FILE = Path("/data/state.json")
STARTED_AT = time.time()
INSTANCE_ID = uuid.uuid4().hex
LOCK = threading.Lock()


def load_state():
    if not DATA_FILE.exists():
        return 1, 0

    obj = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("state must be an object")

    schema = obj.get("schema")
    if VERSION == "v1" and schema != 1:
        raise ValueError("v1 cannot read schema 2")

    if schema == 1:
        count = obj.get("count")
    elif schema == 2:
        metrics = obj.get("metrics")
        count = metrics.get("count") if isinstance(metrics, dict) else None
    else:
        raise ValueError("unsupported schema")

    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError("invalid count")
    return schema, count


def save_state(schema, count):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if schema == 1:
        payload = {"schema": 1, "count": count}
    elif schema == 2:
        payload = {"schema": 2, "metrics": {"count": count}}
    else:
        raise ValueError("unsupported schema")

    temp = DATA_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    os.replace(temp, DATA_FILE)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        body = (json.dumps(payload, sort_keys=True) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/healthz", "/state"):
            self.reply(404, {"error": "not found"})
            return
        try:
            with LOCK:
                schema, count = load_state()
        except (ValueError, OSError) as exc:
            status = 503 if self.path == "/healthz" else 409
            self.reply(status, {"version": VERSION, "error": str(exc)})
            return

        if self.path == "/healthz":
            self.reply(200, {"ok": True, "version": VERSION})
        else:
            self.reply(200, {
                "version": VERSION,
                "instance_id": INSTANCE_ID,
                "started_at": STARTED_AT,
                "schema": schema,
                "count": count,
            })

    def do_POST(self):
        if self.path not in ("/increment", "/upgrade"):
            self.reply(404, {"error": "not found"})
            return
        if self.path == "/upgrade" and VERSION != "v2":
            self.reply(405, {"error": "upgrade only supported in v2"})
            return

        try:
            with LOCK:
                schema, count = load_state()
                if self.path == "/increment":
                    count += 1
                else:
                    # Explicit one-way data migration from S1 to S2.
                    schema = 2
                save_state(schema, count)
        except (ValueError, OSError) as exc:
            self.reply(409, {"version": VERSION, "error": str(exc)})
            return

        self.reply(200, {
            "version": VERSION, "schema": schema, "count": count
        })

    def log_message(self, format, *args):
        # Suppress per-request log noise for the demo.
        pass


if __name__ == "__main__":
    print("app_version=" + VERSION + " instance_id=" + INSTANCE_ID, flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

**Intentional contract incompatibility:**

- Image **v1** understands only `{"schema":1,"count":N}`.
- Image **v2** reads both S1 and S2, while `POST /upgrade` writes `{"schema":2,"metrics":{"count":N}}`.
- Once S2 exists, `v1` returns **HTTP 503** on `/healthz` and **409** on `/state` rather than silently overwriting data.
- `POST /increment` preserves the **current schema** and increments count; only `/upgrade` changes schema.
- `INSTANCE_ID` shows when the process restarted/recreated after rollback.

**This is a minimal atomic file-replacement demo**, not a production transaction/storage engine. Crash safety, `fsync`, cross-container concurrent writers, and replication are omitted; therefore lab steps **never** run two containers concurrently against the same volume.

### 17.1. Build Both Images from the Same Source

```bash
docker buildx build --progress=plain --load \
  --build-arg APP_VERSION=v1 \
  --tag dr007-app:v1 .

docker buildx build --progress=plain --load \
  --build-arg APP_VERSION=v2 \
  --tag dr007-app:v2 .
```

Both images share the same script with different `APP_VERSION` build args, producing distinct build outputs. These tags are **local lab tags only**, not immutable release digests.

### 17.2. Verify Image Identities and Differences

```bash
docker image inspect dr007-app:v1 \
  --format 'id={{.Id}} env={{json .Config.Env}}'
docker image inspect dr007-app:v2 \
  --format 'id={{.Id}} env={{json .Config.Env}}'
```

Expect `APP_VERSION=v1` and `APP_VERSION=v2` respectively. `docker image inspect` inspects only artifact metadata, saying nothing about **volume data or application state**.

## 18. Lab 2 — Run `v1` and Create Schema S1 Data

**Proceed only on an isolated Engine** with no colliding container/volume names and with the lab images built. If preflight `docker volume inspect` showed existing names, stop and pick different names rather than overwriting.

### 18.1. Create the Live Data Volume

```bash
docker volume create dr007-data-live
docker volume inspect dr007-data-live
```

Creating a volume **does not create a backup**. Named volumes persist across container lifecycles unless deleted, living on daemon host storage. If the host/disk dies with no external backup, the volume is lost too.

### 18.2. Run `v1` on Host Loopback

```bash
docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v1

docker ps --filter name=dr007-demo
```

The lab binds `127.0.0.1:18097` to avoid public exposure; this **does not replace TLS/auth** on untrusted networks. On Docker Desktop, loopback binding involves backend forwarding—verify with `docker port dr007-demo`.

### 18.3. Wait for HTTP and Read State

```bash
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done

curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Expected before any writes:

```json
{
  "version": "v1",
  "instance_id": "a-unique-lab-value",
  "started_at": 1796000000.0,
  "schema": 1,
  "count": 0
}
```

`instance_id` and `started_at` are sample values; yours will differ. `/state` is read-only; `state.json` is created on the first write.

### 18.4. Write Twice with `v1`

```bash
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Expect `count=2` and `schema=1`, persisted as:

```json
{
  "schema": 1,
  "count": 2
}
```

### 18.5. Record Runtime/Image Baseline

```bash
docker container inspect dr007-demo \
  --format 'container={{.Id}} image_ref={{.Config.Image}} image_id={{.Image}}'

docker volume inspect dr007-data-live
```

**Checkpoint:** running image `v1`, data S1/count 2, current container ID, volume `dr007-data-live`. No rollback has occurred yet; this is your baseline.

## 19. Lab 3 — Clone S1 State While the App Is Stopped

We need a **pre-migration copy** to prove a restore can bring back the old app, **without overwriting the live volume**. A tiny Alpine helper copies **one small JSON file while the app is stopped**. This **is not production backup/PITR**, and two volumes on the same Docker host offer zero protection against disk/host loss.

### 19.1. Stop the App Before Copying

```bash
# Stop only the lab container:
docker stop dr007-demo
docker ps -a --filter name=dr007-demo
```

Once stopped, no **lab writer** is mutating `state.json`. Real DBs require engine-native consistent backups/quiesce; stopping production containers just to copy raw directories is not standard practice.

### 19.2. Create a Logical Volume Snapshot

```bash
# Only if dr007-pre-v2 does not belong to anything else.
docker volume create dr007-pre-v2

docker run --rm \
  --mount type=volume,source=dr007-data-live,target=/from,readonly \
  --mount type=volume,source=dr007-pre-v2,target=/to \
  alpine:3.23 \
  sh -eu -c 'test -f /from/state.json; test ! -e /to/state.json; cp -a /from/. /to/'
```

The source mounts `readonly`; the destination is a **fresh lab volume**. `test ! -e /to/state.json` guards against overwriting an existing file if the volume name collided. Verify the copy:

```bash
docker run --rm \
  --mount type=volume,source=dr007-pre-v2,target=/snapshot,readonly \
  alpine:3.23 \
  sh -ec 'cat /snapshot/state.json'
```

Expect `{"schema":1,"count":2}` per JSON writer order. **Do not replace `dr007-data-live` with this snapshot.**

### 19.3. Restart `v1` Against the Live Volume

```bash
docker start dr007-demo

for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

**Expected:** `v1` still reads `schema=1, count=2`. `instance_id` changed because `docker stop/start` restarted the process—**not** an image rollback. The volume retained old state and reattached.

### 19.4. Limits of This Clone

- Both Docker volumes live on the **same daemon host/storage**, giving no protection against host/disk loss.
- This is a **cold file copy** in a lab, not an atomic filesystem snapshot.
- Lacks encryption, retention, PITR, off-site copies, and production restore drills.
- If another external writer existed, the copy could still be inconsistent.

It serves strictly to illustrate that **state lives outside the image** and can be cloned while writers are stopped.

## 20. Lab 4 — Deploy `v2` and Upgrade Data S1 to S2

### 20.1. Swap Image via Container Recreation

```bash
# Target only lab container dr007-demo; never remove the volume.
docker stop dr007-demo
docker rm dr007-demo

docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v2
```

The new container runs **image `v2`**, attached to the **same `dr007-data-live` volume** holding S1/count 2. `docker rm` never removes named volumes, nor does it touch `dr007-pre-v2`.

### 20.2. Prove `v2` Reads S1 Before Migration

```bash
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Expect `v2` to return `schema=1, count=2`. This proves **`v2` backward compatibility with S1** (reading old state), not that `v1` can read S2.

### 20.3. Upgrade Schema via Explicit Endpoint

```bash
# Schema-writing step — ONLY on lab volume data.
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/upgrade
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Expect `schema=2, count=2`. The persisted file now reads:

```json
{
  "schema": 2,
  "metrics": {
    "count": 2
  }
}
```

### 20.4. Write Two New Changes Post-Migration

```bash
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 -X POST http://127.0.0.1:18097/increment
curl -fsS --max-time 3 http://127.0.0.1:18097/state
```

Expect `schema=2, count=4`. These represent **two new transactions arriving after the S1/count 2 checkpoint** (in a real system, orders or payments).

### 20.5. Confirm the Snapshot Volume Stayed at S1

```bash
docker run --rm \
  --mount type=volume,source=dr007-pre-v2,target=/snapshot,readonly \
  alpine:3.23 \
  sh -ec 'cat /snapshot/state.json'
```

Expect `schema=1, count=2`. Because it is a separate volume clone, it **did not receive `v2`'s writes**—illustrating why restoring an old backup leaves a **data gap**.

## 21. Lab 5 — Roll Back Image `v1` Against S2 Data: Rollback Fails

This is the **central experiment**. Swap only the image/container, leaving `dr007-data-live` untouched.

### 21.1. Replace `v2` with `v1` on the Same Volume

```bash
# Only dr007-demo in your VM.
docker stop dr007-demo
docker rm dr007-demo

docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v1
```

**Behavior:** the new container runs `dr007-app:v1`, while the volume still holds `{"schema":2,"metrics":{"count":4}}`. No command rolled back the data.

### 21.2. Wait for the Process and Inspect Health

```bash
# May briefly refuse connection until server binds port.
sleep 2

# DO NOT use -f: we want to inspect the HTTP 503 response.
curl -i --max-time 3 http://127.0.0.1:18097/healthz
curl -i --max-time 3 http://127.0.0.1:18097/state

docker ps --filter name=dr007-demo
docker container inspect dr007-demo \
  --format 'image_ref={{.Config.Image}} image_id={{.Image}} running={{.State.Running}}'
```

Expected HTTP responses:

```text
GET /healthz -> HTTP 503
  {"version":"v1","error":"v1 cannot read schema 2"}

GET /state   -> HTTP 409
  {"version":"v1","error":"v1 cannot read schema 2"}
```

**Note:** `docker ps` may still show the container `Up` because the Python HTTP server process stays alive. That proves the **image runtime started**, while application health and data compatibility failed. No automated restart/healthcheck can repair this schema mismatch.

### 21.3. Why Might Switching Back to `v2` Help?

In this lab, `v2` reads S2/count 4, so **rolling forward or redeploying `v2`** preserves the new writes rather than losing them by restoring S1/count 2. In real systems where `v2` carries a serious bug, release a **hotfix `v2.1`** compatible with S2 rather than redeploying the broken `v2` binary unchanged.

### 21.4. Conclusions You Must Never Draw

- "Image rollback worked because `docker ps` says Up" — **business-false**.
- "S2 remaining in the volume proves Docker broke rollback" — **false**; Docker never promises volume rollback.
- "Running `docker restart dr007-demo` again will fix the schema" — **false**; restarts do not transform data formats.
- "Deleting the volume so `v1` creates fresh data equals recovery" — **false**; it destroys live records.
- "Scaling more `v1` replicas will make S2 compatible" — **false**; it just multiplies failing instances.

## 22. Lab 6 — Restore S1 Clone onto a New Volume Without Overwriting S2

Keep `dr007-demo` (`v1`/S2 volume) intact for comparison; **do not write to it**. Create a **separate** volume `dr007-restore-s1` and clone the checkpoint there.

### 22.1. Confirm Destination Volume Does Not Exist

```bash
# If it already exists, DO NOT overwrite. Pick another name.
docker volume inspect dr007-restore-s1
```

Expect `No such volume` beforehand. This is a **non-destructive preflight**, not an error to fix with `prune`.

### 22.2. Clone S1 Checkpoint to the New Restore Volume

```bash
docker volume create dr007-restore-s1

docker run --rm \
  --mount type=volume,source=dr007-pre-v2,target=/from,readonly \
  --mount type=volume,source=dr007-restore-s1,target=/to \
  alpine:3.23 \
  sh -eu -c 'test -f /from/state.json; test ! -e /to/state.json; cp -a /from/. /to/'
```

The S1 snapshot mounts **read-only** as source; the new restore volume is destination. Live volume S2 **is untouched** by the copy.

### 22.3. Start `v1` Against the Restored Volume on Another Port

```bash
docker run -d \
  --name dr007-clone \
  --mount type=volume,source=dr007-restore-s1,target=/data \
  --publish 127.0.0.1:18098:8080 \
  dr007-app:v1

for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18098/healthz; then
    break
  fi
  sleep 1
done

curl -fsS --max-time 3 http://127.0.0.1:18098/state
```

Expect `version=v1, schema=1, count=2`. You **restored the old image with the old data copy** on a separate test instance, **without recovering `v2`'s subsequent writes**.

### 22.4. Comparing the Data Sources

| Branch | Image | Volume | Schema | Expected Count | Conclusion |
| --- | --- | --- | --- | --- | --- |
| `18097` live | `v1` | `dr007-data-live` | S2 | 4, unreadable by `v1` | Image-only rollback failed |
| `18098` clone | `v1` | `dr007-restore-s1` | S1 | 2 | `v1` works, **missing newer changes** |
| Checkpoint | None | `dr007-pre-v2` | S1 | 2 | Pre-migration copy |

An admin glancing only at **HTTP 200 on port 18098** might wrongly think "restored cleanly with zero data loss." In reality, **2 increments** present in the live S2 volume are missing—with orders or payments, that is **data loss needing reconciliation**, not a minor detail.

### 22.5. Does S2 Data Still Exist?

Yes: `dr007-data-live` still holds S2/count 4. Verify with a **read-only** helper:

```bash
docker run --rm \
  --mount type=volume,source=dr007-data-live,target=/current,readonly \
  alpine:3.23 \
  sh -ec 'cat /current/state.json'
```

**Never edit live data with `sed` or overwrite it directly with the checkpoint.** The lab lets you compare every recovery option without destroying newer state.

## 23. Lab 7 — Roll Forward Back to `v2` with Current S2 State

To complete the comparison, switch `dr007-demo` (currently `v1` failing on S2) back to lab image `v2` while **preserving the S2 volume**. This illustrates **reverting to code that understands current data**, not a recommendation to blindly redeploy a buggy `v2` in production.

### 23.1. Switch Runtime Back to `v2` on the Live Volume

```bash
# Lab container on 18097 only:
docker stop dr007-demo
docker rm dr007-demo

docker run -d \
  --name dr007-demo \
  --mount type=volume,source=dr007-data-live,target=/data \
  --publish 127.0.0.1:18097:8080 \
  dr007-app:v2
```

### 23.2. Confirm New Count Survived

```bash
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18097/healthz; then
    break
  fi
  sleep 1
done

curl -fsS --max-time 3 http://127.0.0.1:18097/state
curl -fsS --max-time 3 http://127.0.0.1:18098/state
```

Expected:

```text
18097: v2 + S2 + count=4 (new data preserved)
18098: v1 + S1 + count=2 (old checkpoint clone)
```

**This demonstrates forward compatibility**, not that every incident should roll forward. If `v2` has logic corrupting data, you need a `v2.1` hotfix, repair migration, or alternate recovery based on data and business impact.

### 23.3. Post-Lab Takeaways

1. `v1` starts its process against S2 yet `/healthz` fails: **the fault is in the data/schema contract**, not the Docker image store.
2. `v1` + S1 clone returns HTTP 200 with a lower count: **service availability does not equal full data integrity**.
3. `v2` + S2 returns HTTP 200 and count 4: **code matches state**, yet in production you must still verify the original defect is fixed and side effects are valid.

## 24. Controlled Lab Resource Cleanup

**Do not automatically delete volumes/data at the end of this lesson.** Because this topic focuses on recovery, inspect which volume holds which state before deleting anything.

### 24.1. List Exact Lab Resources

```bash
docker ps -a --filter name=dr007-demo
docker ps -a --filter name=dr007-clone
docker volume inspect dr007-data-live
docker volume inspect dr007-pre-v2
docker volume inspect dr007-restore-s1
docker image inspect dr007-app:v1
docker image inspect dr007-app:v2
```

### 24.2. Stop and Remove Only the Lab Containers When Done

```bash
# Execute ONLY if these are the 2 containers you created:
docker stop dr007-demo dr007-clone
docker rm dr007-demo dr007-clone
```

These commands **preserve named volumes** since `-v` is omitted and the volumes are explicitly named. Never assume any container sharing a name belongs to you without verifying first.

### 24.3. Should You Delete the Volumes?

**Not required.** Keep `dr007-data-live`, `dr007-pre-v2`, and `dr007-restore-s1` if you want to compare them further. If you **explicitly decide** to delete lab data after verifying ownership and finishing checks:

```bash
# OPTIONAL; DO NOT run if you still want the lab data:
# docker volume rm dr007-data-live dr007-pre-v2 dr007-restore-s1

# OPTIONAL; only image tags you built and no longer reference:
# docker image rm dr007-app:v1 dr007-app:v2
```

**Never run `docker system prune -a --volumes` or `docker volume prune` as a learning habit.** Those commands reach far beyond the lab and can destroy other projects' resources. Even tearing down a disposable VM requires owner confirmation that no important data resides on it.

### 24.4. Summary Across Code and Data

| Lab Action | Code | Data | What Was Proven |
| --- | --- | --- | --- |
| Build `v1`/`v2` | Two images | None yet | Images are artifacts separate from data |
| Run `v1` and write | `v1` | S1/count 2 | Named volumes persist state |
| Cold copy S1 | `v1` | S1 checkpoint | A copy exists to test recovery |
| Deploy `v2` + upgrade | `v2` | S2/count 4 | `v2` wrote backward-incompatible data |
| Image-only rollback `v1` | `v1` | S2/count 4 | Container is `Up`, yet `v1` cannot read state |
| Clone restore S1 | `v1` | S1/count 2 | `v1` runs, yet 2 updates are missing |
| Roll forward `v2` | `v2` | S2/count 4 | Preserved newer data in lab scenario |

## 25. Real-World Deployment Scenarios

### Scenario A — "Just Swap the Tag"

A team releases `registry/app:stable` for `v2` and later pushes `v1` back onto **the same `stable` tag**. Already-running containers stay on `v2`, while newly scheduled nodes pull the moved tag.

**Problem:** a mutable tag never updates live containers and produces **same tag, different bytes/digests** across hosts, complicating triage.

**Fix:** pin releases by immutable digest, update/recreate containers via the orchestrator, and inspect actual image IDs/digests on every instance. Registry retention and signature verification must keep `D1` available before incidents strike.

### Scenario B — "`Compose down -v` for a Clean Slate"

Seeing errors after `v2`, an operator runs `docker compose down -v` and then `up` with `v1`. The app boots, yet the database in the named volume is gone.

**Problem:** `down -v` can remove project volumes; persistent data is not an expendable cache. Swapping images never requires deleting data volumes.

**Fix:** assess DB recovery via backups/PITR and freeze writes where forensic recovery may still be needed. Codify in runbooks: **never delete volumes during image rollbacks**.

### Scenario C — "The Database Already Renamed a Column"

`v2` renamed `users.username` to `users.handle` and inserted new rows. Rolling back to `v1` makes every login query fail with a missing-column error.

**Problem:** `S2` broke the data contract with `v1`. Rows written strictly under the new schema make naive down-migrations risky.

**Fix:** ship a compatibility hotfix reading `handle` with `v1` logic, or plan multi-phase expand–contract migrations. Use down-migrations only when tested, backed up, and handling newly created rows.

### Scenario D — "Restored the DB Copy, Yet Orders Vanished"

A pre-deploy DB snapshot was taken at 14:00; `v2` processed 1,000 orders until 14:20. After an error, restoring the 14:00 snapshot brings `v1` to HTTP 200, yet those 1,000 orders disappeared from the DB.

**Problem:** service availability returned, yet **RPO and data integrity failed**. If a payment gateway already charged customers, external money movement still exists outside the DB.

**Fix:** isolate, reconcile event/payment logs, execute approved replay/compensation actions, and obtain approval on any restore cutoff. Never declare rollback finished before transactions reconcile.

### Scenario E — "Secret Rotated, Old Image Cannot Authenticate"

`v2` switched to key `K2` after `K1` was suspected compromised; `v1` supports only `K1`. Reverting to `v1` and re-enabling `K1` makes the app work—while re-exposing a compromised credential.

**Problem:** runtime recovery traded away security.

**Fix:** patch `v1` to support `K2` or fix `v2.1` keeping `K2`. Use overlapping key windows when policy permits; **never reactivate a revoked `K1`**.

### Scenario F — "Swarm Auto-Rolled Back, Yet Events Already Emitted"

Swarm saw `v2` tasks failing health checks and rolled back to the `v1` service spec. Meanwhile, some `v2` tasks already emitted `OrderConfirmedV2` events whose new fields break `v1` queue consumers.

**Problem:** service spec rollback does not un-publish messages or un-ACK queues. Legacy consumers crash or misprocess.

**Fix:** event schema compatibility, versioned consumers, DLQ/replay policies, idempotency, and tracing. Never inspect only `docker service ps` to pronounce the whole system healthy.

### Scenario G — "Same Volume Name on a Different Node"

A Swarm service used Docker local volume `dbdata` on worker A. After an update/rollback, the task moved to worker B, which holds a local volume also named `dbdata`.

**Problem:** identical **logical names** on two hosts hold **completely different datasets**. The scheduler does not copy volume A's bytes to B.

**Fix:** design proper stateful storage, replication, or placement; back up/restore and verify volume driver and node identity before letting DBs take writes.

### Scenario H — "Feature Flag Enabled for 5% of Users"

`v2` enabled a new feature writing records with state `PENDING_REVIEW_V2`. Reverting to `D1` leaves the feature flag `enabled`, or `D1` crashes on the new state value.

**Problem:** the same image behaves differently under config/flags, and users already created new state prior to rollback.

**Fix:** freeze/disable the flag cleanly, ship a bridge reader handling the new enum, or roll forward. Rolling back a flag **never retroactively converts records already written**.

### Scenario I — "Blue–Green Sharing One Database"

Blue is `v1`, Green is `v2`; 5% of traffic shifts to Green. `v2`'s migration alters the shared schema, breaking Blue's DB queries too.

**Problem:** blue–green isolates runtime/traffic only if the data contract allows coexistence. A shared DB couples both fleets.

**Fix:** expand–contract, state isolation where viable, migration choreography, canary data-compatibility tests, and clear rollback windows.

### Scenario J — "Registry Retention Purged the Old Image"

The runbook points to `D1`, yet registry lifecycle rules purged `D1` a month ago. CI can rebuild `v1` source, yet base image tags have changed.

**Problem:** you no longer possess the exact artifact attested in the release record.

**Fix:** retain approved release digests longer, align retention/security policies, and improve build reproducibility. If rebuilding is unavoidable, treat it as a **new artifact requiring full testing/signing/verification**, not identical `D1`.

### Scenario K — "Corrupt Data Already Replicated"

`v2` wrote bad currency conversions to the primary DB; read replicas replicated the bad writes nearly instantaneously.

**Problem:** DB replication is not a point-in-time backup. Failing over to a replica simply switches to **a copy of the same bad data**.

**Fix:** contain the incident, run PITR or application-level repair from audit/event logs, reconcile business records, and verify downstream systems. Never rely on image rollback alone.

### Scenario L — "Readiness Returns 200 While Business Logic Fails"

The `v1` container recreated cleanly and `/healthz` returns 200, yet order status requests return nulls because `v1` misinterprets a new enum in `S2`.

**Problem:** healthcheck checks listener liveness, not full business invariants.

**Fix:** add compatibility tests, synthetic business probes, data integrity checks, error budget gates, and cohort monitoring. Never treat `Running` as the close of an incident.

## 26. Symptom-Based Rollback Troubleshooting Table

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| `docker restart` keeps running `v2` | Restarted existing container; didn't swap image | Inspect `Config.Image`; recreate from exact `D1` if safe |
| Updated Compose `image`, container unchanged | Forgot `up`/recreate, or wrong interpolation | `docker compose config`, inspect image ID |
| `docker compose up` reports image not found | `D1` purged from registry or auth/platform error | Check manifest/digest/credentials; never swap an arbitrary tag |
| `docker pull app:old` returns wrong digest | Mutable tag was retagged | Pull archived verified digest; check registry audit |
| `RepoDigests` empty post local build | Never pushed/pulled from registry | Distinguish local image ID from manifest digest |
| `v1` container `Up` yet endpoint 503 | Incompatible DB/schema/config | App errors, schema revision, config; do not prune volumes |
| `Unknown column` or decode failure | Migration broke backward compatibility | Expand–contract / forward-fix or restore onto clone |
| `v1` fails to decrypt newer rows | Key/algorithm rotation | Keyset policy, compatibility fix; never reuse revoked keys |
| `v1` runs yet logins fail | Old JWT/OAuth/session config | Token issuer/algorithm/key refs, graceful session handling |
| Queue backlog spikes post-rollback | `v1` consumer cannot parse `v2` events | Event schema, DLQ, idempotency, bridge consumer |
| Duplicate payments/emails | Replay/rollback ignored external side effects | Audit transactions, idempotency, compensation |
| DB restored to snapshot yet orders missing | RPO / data gap | PITR or reconciliation from event/payment logs |
| Named volume still holds `S2` | Volumes outlive image lifecycles | **Expected**; check compatibility rather than deleting |
| Volume empty after Swarm reschedule | Local volume lives on another node | Storage driver, node placement, restore |
| `docker compose down -v` ran | Project volumes deleted per scope | Freeze writes, evaluate backups/forensics, escalate IR |
| Swarm rollback succeeded yet business fails | Service spec rollback doesn't undo DB/events | External probes/data checks, forward-fix |
| Rollback fails due to resource limits | `v1` needs different RAM/CPU/config | Reconcile limits/health/readiness before scaling |
| Old image blocked for vulnerabilities | Unpermitted security exception | Deploy verified hotfix/forward release |
| CI rollback targeted wrong Docker context | Pointed at another daemon/cluster | `docker context inspect`, confirm target identity |
| Healthcheck OK yet error rate stays high | Shallow probe; downstream errors | E2E synthetic checks and error tracing |
| `v1` starts yet users mass-logout | Secret/session schema changed | Compatibility, dual-read, user impact plan |
| Green canary breaks Blue | Shared DB schema mutated too early | Expand–contract, isolate state, halt rollout |
| Snapshot copy fails to restore | Inconsistent backup / missing WAL | DB-native backups/PITR and restore testing |
| Rollback script auto-runs down migration | Unsafe migration coupling | Stop automation, review migration and runbook |
| Wrong port/ingress after image swap | Compose/Swarm spec vs. app listen port mismatch | Network, published ports, readiness config |
| Tasks `3/3` yet state missing | Orchestrator counts tasks, not data | DB consistency + external business metrics |

### 26.1. Read-Only Triage Sequence Before Mutating More State

```bash
# Replace placeholders and verify the exact Docker context:
docker context show
docker version
docker container inspect CONTAINER_NAME \
  --format 'ref={{.Config.Image}} image_id={{.Image}} mounts={{json .Mounts}}'
docker image inspect IMAGE_REF \
  --format 'id={{.Id}} digests={{json .RepoDigests}}'

# For the exact Compose project name:
docker compose config --services
docker compose ps -a
docker compose images
```

Note that `.Mounts` and Compose config can reveal internal host paths; never paste verbatim into public tickets. `docker logs` helps inspect app errors when authorized, yet **not all secrets in logs are redacted**.

### 26.2. Inspect All Three State Axes

```text
Axis 1: Running image D?   -> runtime/artifact identity
Axis 2: Data schema S?     -> persisted business state
Axis 3: Config/secrets C?  -> environment/runtime contract

Reverting only D2 -> D1 when S2/C2 are incompatible
  => fails recovery preconditions
```

Whenever data compatibility is uncertain, **halt destructive writes**, clone/restore to verify, and involve DB/app owners before acting.

## 27. Checklist for Deployments with Real Rollback Paths

### 27.1. Before Release

- [ ] Release `D2` has exact digest/platform, commit, and CI run/provenance recorded?
- [ ] Artifact `D1` is retained long enough in the registry and remains security-permitted to pull?
- [ ] Both `D1`/`D2`, configs `C1`/`C2`, secret refs, and deployment spec revisions archived?
- [ ] Current schema/migration revision and target `S2` documented?
- [ ] Tested **`v1` reading/writing `S2` state**, or flagged image-only rollback as blocked?
- [ ] Migrations follow expand–migrate–contract with compatibility paths?
- [ ] New data (enums/events/statuses/JSON objects) will not break legacy consumers during the rollback window?
- [ ] Rollback window and criteria for contracting/dropping legacy schema defined?
- [ ] Backups/PITR tested in an isolated restore matching RPO/RTO?
- [ ] Accountable owners confirmed across DB, storage, secret manager, queues, and external integrations?
- [ ] Container writable layer is never the sole storage for critical state?
- [ ] Volumes, bind mounts, storage drivers, and node placement verified?
- [ ] Security impact of reusing old images/secret versions evaluated?
- [ ] Canary/blue–green/progressive rollout, traffic draining, and readiness configured?
- [ ] Metrics/alerts track business invariants beyond HTTP healthchecks?
- [ ] CI gate blocks destructive migrations while the rollback window remains open?

### 27.2. During Release

- [ ] Pre-change timestamps and `D1`/`C1`/`S1` state recorded?
- [ ] Migrations run via a dedicated actor/privilege with DB locking/idempotency?
- [ ] Image rollout paced per plan instead of blasting every replica simultaneously when avoidable?
- [ ] Request failures, latency, CPU/memory, DB locks, and error budgets monitored?
- [ ] Consumer/producer versions and event schemas monitored?
- [ ] Feature flags generating `S1`-breaking data kept disabled prior to compatibility gates?
- [ ] Actual registry/digests on workers/containers match the release record?
- [ ] Backup checkpoints and incident response paths remain accessible?

### 27.3. When Errors Appear

- [ ] Separated **code**, **data corruption**, **config**, **secret**, **network**, and **external API** causes?
- [ ] Identified current `D2`/`C2`/`S2` state and impact of recent writes?
- [ ] Considered halting only harmful write paths/queue jobs rather than taking down everything?
- [ ] Proven evidence that `v1` + current `S2`/`C2` are compatible and safe?
- [ ] If not, selected approved forward-fix/clone restore/PITR?
- [ ] Assessed data gaps, duplicate transactions, and external side effects?
- [ ] Avoided `down -v`, `volume prune`, `rm -f`, or automatic down migrations?
- [ ] Incident owner assigned and notifications sent per SLA/data sensitivity?

### 27.4. Post-Recovery

- [ ] Runtime verified on the exact approved image digest, not just a tag?
- [ ] Current schema, configs, and secret refs match the running image?
- [ ] External readiness, synthetic business probes, and SLOs pass?
- [ ] DB row counts, constraints, transactions, and invariants reconciled?
- [ ] Queue offsets, retries, idempotency, and external payment/webhook states reviewed?
- [ ] Affected data after the restore checkpoint has a reconciliation plan and owner?
- [ ] No mixed old/new workers remain using incompatible data protocols?
- [ ] Actual measured RPO/RTO, lost/duplicate events, and residual risks logged?
- [ ] Evidence, logs, and backups retained per retention and privacy policies?
- [ ] Root cause and preventive tests/feature flags/rollout gates added?

## 28. Self-Check Questions and Exercises

**Q1.** What exact part of a deployment does an "image rollback" revert, and what parts do not revert automatically?

**Q2.** Why does sharing tag `app:stable` not prove two machines run the same artifact?

**Q3.** Is a local `docker inspect` Image ID always equal to the registry OCI index digest?

**Q4.** Does `docker restart APP` pull and apply an older image?

**Q5.** Why can a freshly created `v1` container still see `S2` data written by `v2`?

**Q6.** How do named volumes differ from container writable layers on recreation?

**Q7.** In Compose, does editing `image:` and running `docker compose up -d` restore named volumes to an earlier snapshot?

**Q8.** Why is `docker compose down -v` dangerous during data rollbacks?

**Q9.** Does Swarm `docker service rollback` roll back SQL migrations?

**Q10.** Does `update_config.failure_action: rollback` catch every business regression?

**Q11.** Why can a 3-replica service still lose data if a task reschedules to another worker?

**Q12.** Give an example of a migration breaking backward compatibility even though `v2` reads `S1`.

**Q13.** Why does `ALTER TABLE ... RENAME COLUMN` need extreme care while `v1` runs?

**Q14.** Define a rollback window and when it should close.

**Q15.** What is the purpose of expand–migrate–contract?

**Q16.** Why do dual-writes need separate transaction/consistency analysis?

**Q17.** Do down migrations always reverse data changes completely?

**Q18.** Snapshot at 09:10, incident at 09:30, snapshot restored. What is the potential data gap?

**Q19.** How do RPO and RTO differ?

**Q20.** Why does DB replication not replace PITR/backups when an app writes bad data?

**Q21.** Can copying filesystem files of an actively writing DB volume with `cp` count as a consistent backup?

**Q22.** What is the advantage of restoring a clone onto a new volume/DB instance rather than overwriting live data immediately?

**Q23.** If `v2` introduced a new enum `v1` doesn't understand, what must happen before rolling back to `D1`?

**Q24.** If `v1` only supports a revoked token signing key `K1`, should you re-enable `K1` to roll back?

**Q25.** Why can image `D1` paired with config `C2` still fail even when `D1` and data are compatible?

**Q26.** Does reverting a feature flag delete business records already written under the `v2` feature?

**Q27.** A payment webhook already fired under `v2`. Does image/DB rollback retract that webhook?

**Q28.** Why must queue offsets/ACKs and event schemas be included in rollback plans?

**Q29.** How does idempotency help when replaying messages post-restore?

**Q30.** When should you pick forward-fix over image rollback?

**Q31.** Does blue–green deployment automatically keep Blue's DB schema compatible after Green migrates?

**Q32.** Why is a canary unsafe if the canary writes schema-breaking data?

**Q33.** If the registry purged `D1`, can you rebuild `v1` and assume it is the identical artifact?

**Q34.** In the lab, after `v2` upgraded to `S2` and count 4, what did rolling back to `v1` on the live volume return?

**Q35.** `v1` with the S1/count 2 clone worked, yet what was missing compared to live state?

**Q36.** Why did the lab avoid overwriting live volume `S2` with checkpoint `S1`?

**Q37.** Does `v2` working again on S2/count 4 prove a `v2` deployment bug was fixed?

**Q38.** When image rollback reports success yet error rates and data invariants fail, what should you conclude?

**Q39.** List at least six fields required in a release manifest for safe rollbacks.

**Q40.** Design a pipeline gate checking rollback eligibility for a `v2` release with a schema migration.

### Suggested Answers

1. It reverts the container image/runtime code (recreating containers/tasks per spec); volumes, databases, configs/secrets, queues, object stores, and external side effects do not revert automatically.
2. Tags are mutable and can be repushed/retagged; hosts pulling at different times can get different digests.
3. No. Local image IDs differ from registry manifest/index digests, especially for multi-platform images.
4. No. It restarts the existing container process with its existing image and config; changing images requires recreation.
5. Because named volumes and external DBs retain current state across container/image replacement.
6. Named volumes have lifecycles independent of containers and survive recreation; writable layers belong to the old container and vanish on removal.
7. No. Compose updates the model/image/containers without restoring volume snapshots.
8. It can delete project named/anonymous volumes and cause data loss; never use it for image rollback.
9. No. Swarm rolls back service specs/task templates without running reverse DB migrations or restores.
10. No. It reacts only to Swarm-observed task update failures, missing many business invariant bugs.
11. Same-named local volumes on different nodes do not share bytes; the scheduler merely recreates tasks.
12. `v2` reads `S1` yet transforms persisted data to `S2` with new enums or JSON structures `v1` cannot parse.
13. `v1` queries still reference the old column name and fail immediately after rename; use expand/bridge phases.
14. The period during which `v1` is proven compatible with live data/config; it closes once schemas/flags/keys contract and recovery shifts to forward-fix/restore.
15. Evolving schemas through compatible steps, supporting mixed versions and a rollback window while deferring destructive drops.
16. Two separate writes can diverge if one fails or lacks atomicity; requires consistency controls and backfill verification.
17. No. Data may have been dropped/transformed irreversibly, new records written, or external side effects emitted.
18. Roughly 20 minutes of updates may be lost or need reconciliation, depending on PITR and event logs.
19. RPO is acceptable data loss; RTO is target time to restore acceptable service operation.
20. Replicas replicate logical corruption and accidental deletes too; backups/PITR retain historical restore points.
21. Not guaranteed. Use DB-native backups/quiesce/snapshot protocols and engine WAL/checkpoints.
22. Preserves live data/evidence intact while letting you test readability and reconcile before cutover.
23. Run compatibility tests, deploy a bridge reader, or fix forward—never roll out `v1` if it crashes on the enum.
24. No. Reactivating revoked keys reopens security exposure; ship a patched compatibility release supporting the new keyset.
25. `C2` ports, env schemas, feature flags, secret refs, networks, or external endpoints may break `v1`.
26. No. Flag toggles only affect future execution; already-written records and side effects persist.
27. No. Execute compensating actions or reconciliation with the recipient using idempotency.
28. Legacy consumers can fail on new messages, and offsets/replays can cause data gaps or duplicates.
29. Deduplicates retries/replays via event/request identifiers, though it doesn't solve every external side effect alone.
30. When new data/config breaks `v1` and recent records must be kept, or `v1` carries severe vulnerabilities/obsolete secrets.
31. No. Green's shared DB migration can break Blue; maintain data compatibility or isolate state.
32. Canaries can write data breaking the shared contract before traffic scales; gate on data compatibility.
33. No. Base images, dependencies, and toolchains can drift; a rebuilt image is a new artifact needing full verification.
34. `v1` container stays `Up`, yet `/healthz` returns 503 and `/state` returns 409 due to `S2` incompatibility.
35. The two post-checkpoint increments representing newer business data; clone restore has a data gap.
36. To preserve S2/count 4 with newer writes intact, enabling side-by-side comparison and safe recovery choices.
37. No. It only proves lab `v2` reads `S2`; production still needs the actual bug fix and external business checks.
38. Only runtime/image reverted, not safe service recovery; triage data, config, and side effects.
39. Source commit, CI run/builder, image digest/platform, config revision, secret refs, schema revision, backup checkpoint, rollback window/owner.
40. Build `D2` from trusted commit; migrate clone `S1 → S2`; run `D1 + S2` and mixed-version tests; verify config/secret/event contracts; check PITR; set rollback allowed/blocked in the release manifest.

## 29. Quick Reference: Docker Commands and Rollback Meanings

| Command/Concept | What It Does | What It Does Not Do |
| --- | --- | --- |
| `docker image pull IMAGE@sha256:...` | Fetches exact artifact by registry digest | Does not swap running containers |
| `docker image inspect IMAGE` | Inspects local artifact metadata | Does not verify business state |
| `docker container inspect NAME` | Inspects config, image ID, mounts, state | Does not prove DB compatibility |
| `docker restart NAME` | Restarts an existing container | **Does not revert `v2` back to `v1` image** |
| `docker stop` + `rm` + `docker run D1` | Creates a new container with `D1` per plan | **Does not restore volumes/DB** |
| `docker compose config` | Prints resolved Compose model | Does not deploy or check DB compatibility |
| `docker compose pull api` | Pulls image per config | Does not recreate running containers |
| `docker compose up -d api` | Applies Compose model, recreating if needed | Does not roll back schemas/data |
| `docker compose down` | Stops/removes project containers/networks | Does not delete external persistent data |
| `docker compose down -v` | Can delete project/anonymous volumes per semantics | **Not rollback; risks data loss** |
| `docker service update --image ...` | Updates Swarm service spec and tasks | Does not restore external DBs/volumes |
| `docker service rollback SERVICE` | Reverts Swarm service spec per supported history | Does not undo external side effects |
| Named volume | Persists state outside container writable layer | Not a backup/PITR or cross-node replication |
| DB-native backup/PITR | Restores data to a chosen recovery point | Does not undo payment/webhook/queue effects |
| Forward-fix | Patches code/migrations to handle current data | Does not automatically reconcile past bad writes |

Never run any command from this table without confirming **Docker context/owner, artifact digest, database compatibility, backups, and approval**.

## 30. Self-Assessment Across Three Tiers

| Tier | Learning Objective | How to Verify |
| --- | --- | --- |
| **Foundational** | Distinguish image, container writable layer, volume, external DB | Explain why `v1 + S2` returned 503 in the lab |
| **Applied** | Track image revisions, check data compatibility, clone to test restore | Compare count 2 snapshot vs. count 4 live without overwriting |
| **Operational** | Design rollout/rollback gates and runbooks covering RPO/RTO, secrets, queues | Choose `v1`/bridge/forward-fix from the matrix with evidence |

**Not a formal certification rubric.** The aim is defeating two traps: (1) "old tag = old system state" and (2) "image rollback succeeded = data and business fully recovered."

## References

### Docker Engine, Images, Containers, and Volumes

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named volume lifecycles, mounts, and container-independent persistence.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host data, permissions, and host-path coupling risks.
- [Docker Docs — Docker Engine overview](https://docs.docker.com/engine/docker-overview/): distinguishing images, containers, daemons, and runtimes.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): recreating containers, `--mount`, ports, env, and lifecycle.
- [Docker Docs — Docker container restart](https://docs.docker.com/reference/cli/docker/container/restart/): restarting an existing process without swapping images.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting image ID, config, mounts, and health.
- [Docker Docs — Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): local image metadata, tags, and digests.

### Docker Compose, Swarm, and Image Releases

- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): how Compose applies models and recreates containers.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): effect of `-v` and resource teardown scope.
- [Docker Docs — Docker Compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pulling images without replacing running containers.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `image`, `healthcheck`, env, ports, and volumes.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named and external volumes in projects.
- [Docker Docs — Deploy services in Swarm](https://docs.docker.com/engine/swarm/services/): desired state, update/rollback behavior, and placement.
- [Docker Docs — Docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): service spec rollback per Swarm capabilities.
- [Docker Docs — Docker service update](https://docs.docker.com/reference/cli/docker/service/update/): rolling updates and update options.
- [Docker Docs — Docker build best practices](https://docs.docker.com/build/building/best-practices/): base image tags/digests and build reproducibility considerations.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM bound to artifacts.

### Data Recovery and Compatible Change Design

- [PostgreSQL Documentation — Backup and Restore](https://www.postgresql.org/docs/current/backup.html): database backup types and restore workflows.
- [PostgreSQL Documentation — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): WAL/PITR, restore points, and operational limits.
- [Martin Fowler — Parallel Change](https://martinfowler.com/bliki/ParallelChange.html): expand–migrate–contract thinking for non-breaking changes.
- [Martin Fowler — BlueGreenDeployment](https://martinfowler.com/bliki/BlueGreenDeployment.html): two-environment deployments and shared-state boundaries.

**Conclusion:** Rolling back to an older image is a recovery tool for the **execution/runtime code layer**, not a rewind button for the entire system. After releasing `v2`, **schemas/data `S2`, configs `C2`, secrets, queue offsets, object storage, and external side effects** may have changed; therefore, **`v1` is a valid rollback choice only when proven safe to read and write current state**. Preserve exact image digests and release manifests, design migrations with **expand–migrate–contract**, maintain rollback windows, backups/PITR, and restore drills. When compatibility no longer holds, choose a **bridge release/forward-fix or data recovery with reconciliation**—never run down-migrations, delete volumes, or overwrite live data reflexively. An incident ends only when **the image is right, config is compatible, data is consistent, and business logic has recovered**, not merely when the container shows `Up`.
