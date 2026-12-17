# Backing Up Configuration, Incident Recovery, and Building Operational Runbooks

## 1. Objectives and Scope

Nginx commonly serves as the entry point for multiple websites and APIs. A minor fault in a virtual host, TLS certificate, upstream, or DNS can disrupt every downstream service. Configuration backups and prepared recovery procedures let operations restore services controllably when servers fail, configs break, certificates expire, data is deleted, or deployments cause outages.

In the **NETWORK_PROXY_NGINX** module, this lesson covers every component requiring protection when operating Nginx as a web server and reverse proxy: Nginx configs, deployment configs, certificates/keys, secrets, images/versions, backend persistent data, logs, and dependency docs. It also explains how to define RPO/RTO, design backup plans, test restore capability, and author step-by-step runbooks any on-call engineer can execute.

After this lesson, learners will be able to:

- Distinguish which data needs backups vs. which can be rebuilt.
- Design backup schedules, retention, encryption, and offsite copies.
- Back up Nginx/Compose configs, certificates, secrets, and persistent data consistently.
- Restore Nginx onto fresh hosts/containers and verify live traffic.
- Handle common incidents such as broken configs, expired certificates, host loss, corrupted volumes, and unavailable upstreams.
- Build runbooks with triggers, severity levels, verification commands, rollback steps, and closure criteria.

## 2. Distinguishing Backup, Restore, Disaster Recovery, and Runbooks

| Concept | Meaning | Nginx Example |
| --- | --- | --- |
| Backup | Creating a usable copy for recovery | Saving Nginx config, Compose files, certificates, and backend volumes |
| Restore | Returning data/config from backups to a target | Restoring `/etc/nginx` and running `nginx -t` |
| Disaster recovery (DR) | Restoring service after severe host/site/region loss | Provisioning a new host, restoring secrets, shifting traffic |
| Runbook | Ordered operational instructions for a specific task/incident | Procedure for handling widespread 502s or expired certificates |
| Playbook | Broader response workflow spanning multiple roles and branches | Coordinating recovery of an entire reverse proxy cluster outage |

A backup is valuable only if it can be read and restored. A cleanly written archive lacking decryption keys, manifests, or dependencies is not a complete recovery plan.

Runbooks must be written for an on-call engineer who may never have deployed the system. Each step should state its purpose, command or action, expected result, and next step if verification fails.

## 3. Defining RPO and RTO

Two core targets of any DR plan:

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time. An RPO of 1 hour means worst-case data newer than the latest backup may be lost up to roughly 1 hour.
- **RTO (Recovery Time Objective):** target duration to restore service to an acceptable operational level.

Illustrative examples:

| Component | Reference RPO | Reference RTO | Notes |
| --- | --- | --- | --- |
| Nginx configs and Compose files | Near 0 when managed in Git | 15–30 minutes | Can check out a known-good revision |
| TLS certificates and private keys | Per issuance/renewal process; needs secure recovery copy | 30–60 minutes | Certificates can be re-issued if CA and domain validation are ready |
| Backend databases | Per backup/WAL/binlog policy | Per service tier | Needs consistent backups and PITR drills if required |
| Persistent uploads/files | Per data mutation rate | Per size and restore throughput | Snapshots or incremental backups |
| Nginx cache | Normally no RPO required | Rebuilt post-recovery | Account for backend load during cache warm-up |

Figures here are starting discussion points. Service owners and business stakeholders must agree on RPO/RTO based on impact, compliance, cost, and technical feasibility.

### 3.1. Estimating Recovery Time

RTO is more than file-copy duration. Total recovery time includes:

1. Detecting and confirming the incident.
2. Deciding to invoke DR.
3. Provisioning hosts/networks/firewalls/DNS.
4. Retrieving and decrypting backups.
5. Installing runtimes or launching container images.
6. Restoring configs, secrets, certificates, and data.
7. Verifying Nginx, backends, TLS, and health endpoints.
8. Shifting traffic, monitoring errors, and communicating recovery.

Measure these intervals during drills to establish true RTO. Never mistake backup job duration for recovery time.

### 3.2. Choosing RPO by Data Class

Infrequently changing Nginx configs can be committed on every edit with daily repository backups. Backend databases mutate constantly and require native backups plus transaction logs/WAL for tight RPOs. Caches regenerate from origins; avoid applying database-grade backup frequency to caches holding no source-of-truth data.

## 4. Inventorying What Needs Backing Up

Before scheduling backups, inventory each environment recording owner, location, dependencies, sensitivity, and restore procedure.

### 4.1. Nginx Configuration

Components commonly needing protection:

- `/etc/nginx/nginx.conf`.
- `conf.d/`, `sites-available/`, `sites-enabled/`, or actual distro include directories.
- Virtual hosts, locations, upstreams, rewrites, maps, and access/rate-limit policies.
- Snippets included from outside the main Nginx directory.
- Log formats, access/error log destinations, and `logrotate` configs.
- Custom `systemd`/service units, PID paths, user/group configs, and OS limits.

Never assume all systems share identical layouts. Capture `nginx -V`, `nginx -T`, and package versions to know which modules are compiled in and which files config includes.

`nginx -T` helps inventory effective configuration, yet output can contain internal details or accidentally embedded secrets. Store and share it as a sensitive artifact; prefer keeping reviewed source configs in version control.

### 4.2. Deployment and Runtime Configuration

For Docker/Compose or container platforms, inventory:

- `compose.yaml` and override files.
- Dockerfiles, build scripts, and image config files.
- Image registries, tags, and deployed digests.
- Environment variable names and value sources.
- Networks, port mappings, volumes, health checks, and restart policies.
- Docker Engine, Compose plugin, and Nginx versions.
- Firewalls/security groups, DNS records, load balancers, and external routing.

Never treat a container writable layer as a backup. Containers rebuild from images; persistent data must live in dedicated volumes or durable storage backed up independently.

### 4.3. Certificates, Private Keys, and Secrets

Inventory certificate chains, private keys, DH parameter files if used, ACME accounts/configs, certificate issuance API tokens, registry credentials, and backend secrets used by Nginx/apps.

Private keys and secrets must be backed up separately under strict protection:

- Encrypt before sending to backup storage.
- Restrict read permissions by role and audit access.
- Never place private keys into Git, image layers, tickets, or logs.
- Store decryption keys in a secret manager/KMS or escrow independent of backup storage.
- Maintain revocation and re-issuance workflows if exposure is suspected.

If certificates can be re-issued rapidly from your CA, prefer controlled re-issuance over retaining long-lived copies of private keys. When restoring exact private keys is mandatory (e.g., certificate pinning or tight integrations), protect those backups accordingly.

### 4.4. Application and Backend Data

Nginx rarely owns business data. Identify where data lives—databases, object storage, file uploads, message queues, or backend volumes. Partner with each system owner to select native backup tools, retention, and restore procedures.

Examples:

- PostgreSQL: logical backups with `pg_dump`, physical backups, and WAL archiving for PITR.
- MySQL: logical dumps or physical backups plus binlogs for point-in-time recovery.
- File uploads: checksum-verified snapshots/incremental backups.
- Object storage: versioning, replication, and lifecycle policies.
- Redis/caches: clarify whether data is rebuildable cache or durable business state.

Never `tar` a running database data directory without engine-consistent snapshots or native backup mechanisms.

### 4.5. Data Typically Excluded from Backups

Rebuildable data:

- Nginx proxy caches when origins hold authoritative data.
- Container image layers re-pullable from registries, provided digests and pull credentials are saved.
- Container runtime state and temporary files.
- Runtime sockets, PID files, and in-memory DNS caches.

Exclude items only after confirming they contain no unique source data. If cold-cache warm-up risks spiking backend load, document mitigation in the recovery plan.

## 5. Designing a Backup Policy

### 5.1. The 3-2-1 Rule

A widely adopted baseline:

- Keep at least 3 copies of data.
- Store across at least 2 different media/storage types.
- Keep at least 1 copy offsite or in an independent fault domain.

For critical systems, add immutable backups or object locks so ransomware or accidental deletion cannot wipe backups. Backup service accounts should not share admin rights with Nginx hosts.

### 5.2. Schedule and Retention

Example starting policy:

| Artifact | Frequency | Illustrative Retention | Verification Method |
| --- | --- | --- | --- |
| Nginx/Compose source | Every change + daily repo backup | Per Git and backup policy | Checkout, diff, and `nginx -t` |
| TLS/secrets | On issuance/renewal/rotation | Per secret policy | Verify metadata, permissions, and test-env decryption |
| Databases | Daily + continuous logs for PITR | 30 days or per requirement | Test restore and verify records |
| Persistent files | Daily incremental, periodic full | Per RPO/RTO | Sample restore and checksums |
| Inventories/runbooks | Every change | Retain version history | Review during drills |

Actual retention must satisfy regulatory, privacy, and cost requirements. Control pruning of old backups; overly short retention can prevent recovering to before a security compromise occurred.

### 5.3. Encryption and Access Control

Encrypt data in transit and at rest. Manage encryption keys independently from backup data; losing both the backup and its key prevents recovery. Enable audit logging for create, read, delete, and retention edits.

Apply least privilege:

- Backup accounts can only read source data and write to backup repositories.
- Restore accounts use separate credentials granted only when needed.
- Nginx admins do not automatically hold delete permissions on offsite backups.
- Enforce MFA on backup and KMS admin consoles where supported.

### 5.4. Verifying Integrity

Every backup needs minimal metadata: timestamp, host/environment, config revision, image digest, artifact list, size, checksum, encryption/key reference, and job status.

After a backup completes:

1. Verify job exit code.
2. Verify files/repositories exist with reasonable sizes.
3. Generate or verify checksums.
4. Test listing/reading contents using restore permissions.
5. Periodically test decryption in an isolated test environment.
6. Log outcomes and alert on failures or missed schedules.

A successful file transfer does not prove the service can boot from it. Restore testing is stronger evidence than green backup dashboards.

## 6. Backing Up Nginx Configs and Deployment Artifacts

### 6.1. Store Sources in Version Control

Manage non-secret files in Git:

~~~text
deployment/
├── compose.yaml
├── nginx/
│   ├── nginx.conf
│   └── conf.d/
├── app/
│   └── Dockerfile
├── scripts/
│   ├── backup-config.sh
│   └── restore-config.sh
└── runbooks/
    ├── nginx-config-rollback.md
    └── site-recovery.md
~~~

Link every deployment to its commit ID, image digest, and environment. Review config edits via pull requests or equivalent approvals; avoid manual production edits that never return to the repository.

### 6.2. Create Checksummed Config Archives

On Linux, example archiving Nginx and Compose configs:

~~~bash
sudo tar --acls --xattrs --numeric-owner -czf nginx-config-2026-12-06.tar.gz \
  /etc/nginx \
  /opt/my-stack/compose.yaml \
  /opt/my-stack/nginx

sha256sum nginx-config-2026-12-06.tar.gz \
  > nginx-config-2026-12-06.tar.gz.sha256
~~~

Adjust paths and filenames for your environment. `--acls`, `--xattrs`, and `--numeric-owner` preserve file metadata on supporting systems; restoring requires proper privileges and attention to UID/GID alignment. Exclude secret directories from this archive unless protected by dedicated encryption and access controls.

Store archives in encrypted/offsite backup storage, not solely on the Nginx host filesystem. Host disk failures wipe co-located archives too.

### 6.3. Save Deployment Manifests

Manifests record exactly which components to restore:

~~~yaml
environment: production
captured_at: "2026-12-06T02:00:00Z"
nginx:
  version: "1.28.x"
  config_revision: "git:4f8c2a1"
  image: "nginx:stable-alpine@sha256:REPLACE_WITH_REAL_DIGEST"
application:
  image: "registry.example.com/team/app@sha256:REPLACE_WITH_REAL_DIGEST"
compose_revision: "git:4f8c2a1"
backup:
  archive: "nginx-config-2026-12-06.tar.gz"
  checksum_file: "nginx-config-2026-12-06.tar.gz.sha256"
~~~

Digests above are placeholders; substitute real digests before use. Manifests never hold passwords, private keys, or tokens—only references to secret versions in a secret manager.

### 6.4. Validate Configuration Before Backing Up

Before capturing a snapshot:

~~~bash
sudo nginx -t
sudo nginx -T > nginx-effective-config.txt
nginx -v 2>&1
nginx -V 2>&1
~~~

Store inventory outputs with restricted permissions since `nginx -T` prints included file contents. If `nginx -t` fails, do not mark the current config as a good baseline; store broken states separately for troubleshooting while retaining the prior known-good config.

## 7. Consistent Persistent Data Backups

### 7.1. Classify Volumes

Before backing up Docker volumes, determine what each volume holds:

| Volume Type | Handling |
| --- | --- |
| Database data directory | Use native DB backup tools or DB-consistent snapshots per vendor docs |
| File uploads | Quiesce writes or use consistent filesystem/storage snapshots |
| Nginx cache | Normally rebuildable; back up only with business justification |
| Temp files/sockets/PIDs | Do not back up as persistent data |
| Certificate/secret mounts | Back up separately with encryption and strict access controls |

Never snapshot an actively written database volume arbitrarily. Raw filesystem snapshots may only be crash-consistent; application consistency requires coordinating with the database engine, freeze/snapshot hooks, or native backups.

### 7.2. Example PostgreSQL Backup with pg_dump

With PostgreSQL in Compose, create a logical backup using native database tools:

~~~bash
mkdir -p backup
docker compose exec -T db pg_dump -U appuser -d appdb -Fc \
  > backup/appdb-2026-12-06.dump
test -s backup/appdb-2026-12-06.dump
sha256sum backup/appdb-2026-12-06.dump \
  > backup/appdb-2026-12-06.dump.sha256
~~~

Adjust service, database, user, and paths to your environment. This assumes database service `db` and secure authentication configured inside the container or via appropriate credential mechanisms. Never put passwords directly in command lines, shell history, or runbooks.

`pg_dump` generates a consistent snapshot for a single live database, yet does not capture roles/global objects. Back up globals separately via `pg_dumpall --globals-only` if needed and secure that file as sensitive data. For large databases or tight RPOs, use physical backups plus WAL archiving for point-in-time recovery.

### 7.3. Example Backup of a Docker Named Volume Holding Files

When a volume holds uploaded files and writes can pause during backup:

~~~bash
docker compose stop app
mkdir -p backup
docker run --rm \
  -v app_uploads:/source:ro \
  -v "$PWD/backup:/backup" \
  alpine:3.21 \
  tar -czf /backup/app-uploads-2026-12-06.tar.gz -C /source .
sha256sum backup/app-uploads-2026-12-06.tar.gz \
  > backup/app-uploads-2026-12-06.tar.gz.sha256
docker compose start app
~~~

Replace `app_uploads` with the actual volume name. Stop writers before archiving so files do not mutate mid-read. For large volumes or low-downtime needs, use consistent storage snapshots instead of long app stops.

Never run this tar procedure against a live database volume. Use database-native tools or database-supported snapshots.

### 7.4. Restore Volume into a New Target Volume

Test restores into a fresh empty volume, never overwriting live production volumes:

~~~bash
docker volume create app_uploads_restore
docker run --rm \
  -v app_uploads_restore:/target \
  -v "$PWD/backup:/backup:ro" \
  alpine:3.21 \
  tar -xzf /backup/app-uploads-2026-12-06.tar.gz -C /target
~~~

Check file counts, ownership, permissions, and checksums of key files. Swap the restored volume into service only after the data owner validates its contents.

### 7.5. Verify Database Backups via Test Restore

Restore into an isolated test database/schema:

~~~bash
createdb -U appuser appdb_restore_test
pg_restore -U appuser -d appdb_restore_test \
  backup/appdb-2026-12-06.dump
~~~

Inspect schemas, sample row counts, constraints, and representative business queries. Never restore dumps over active production databases without an approved migration/replacement plan. Record database version, restore duration, and any errors encountered.

## 8. Backing Up Certificates and Secrets

### 8.1. Certificate Lifecycle

Certificates expire. Runbooks must document:

- Domains/SANs and certificate issuers.
- Locations of full chains and private keys.
- Issuance/renewal system (ACME, internal CA, or managed certs).
- Owner of DNS challenge/API credentials.
- Pre-expiry alert thresholds.
- How new certificates load into Nginx and how to verify post-reload.

When using ACME, inventory account metadata, renewal configs, and DNS challenge credentials. Never assume copying only the current certificate enables future renewals.

### 8.2. Store Secrets Separately

Secret backups require dedicated encryption and access controls. Record secret versions/references in manifests, never secret values. Verify emergency accounts can retrieve secrets if the primary secret manager becomes unreachable.

If private keys or API tokens are suspected compromised, prioritize revoking/rotating per security policy. Restoring a compromised secret reintroduces the active security vulnerability.

### 8.3. Verify Certificates After Restore

Example certificate and private key checks:

~~~bash
openssl x509 -in /etc/nginx/certs/fullchain.pem \
  -noout -subject -issuer -dates -ext subjectAltName
openssl pkey -in /etc/nginx/certs/privkey.pem -check -noout
~~~

Confirm the private key matches the certificate's public key by comparing public keys extracted from each file. Then verify chain/hostname from a test client and run `nginx -t`. Never print private keys to terminal logs.

Example comparing public key fingerprints from certificate and private key:

~~~bash
openssl x509 -in /etc/nginx/certs/fullchain.pem -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | sha256sum
openssl pkey -in /etc/nginx/certs/privkey.pem -pubout -outform DER \
  | sha256sum
~~~

Both fingerprints must match identically. Protect outputs and never replace this check by printing private keys to screen.

## 9. Automating Backups

### 9.1. Principles for Backup Jobs

A backup job must:

1. Confirm source data and backup targets are reachable.
2. Ensure configs or databases are in a consistent state.
3. Run the tool suited to each data type.
4. Encrypt and transfer to offsite repositories.
5. Verify checksums and readability.
6. Log outcomes, sizes, durations, and revisions.
7. Alert on job failures or missed schedules.

Never let jobs fail silently. Monitor both backup age and run duration; a job that succeeds too slowly can violate RPO.

### 9.2. Example Using Restic

Restic backs up config directories to encrypted repositories. The example assumes repository and password are supplied externally via secure secrets/environment:

~~~bash
restic snapshots
restic backup /etc/nginx /opt/my-stack
restic check
restic forget --keep-daily 7 --keep-weekly 4 --keep-monthly 12 --prune
~~~

Initialize the repository once with `restic init` prior to the first backup. Before running, configure `RESTIC_REPOSITORY` and `RESTIC_PASSWORD_FILE` per environment. Never embed passwords in scripts or command history. `restic check` verifies repository structure; schedule `restic check --read-data` to read and verify full backup data, noting higher I/O and duration. `forget`/`prune` deletes snapshots outside retention; run only after confirming repository health, retention policies, and offsite copies.

### 9.3. Scheduling and Monitoring

Run jobs via `systemd` timers, platform schedulers, or CI pipelines. Regardless of tool, ensure:

- Locking to prevent overlapping runs if a prior job is still running.
- Bounded timeouts and retries.
- Dedicated logs without secret values.
- Alerts whenever the newest verified backup ages past RPO.
- Periodic repository checks and restore drills.
- Jobs never prune the latest known-good backup until a newer one is verified.

## 10. Restore Testing and DR Drills

### 10.1. Why Drill?

Restore tests uncover problems backup jobs miss: missing include files, missing Nginx modules, wrong permissions, lost secrets, mismatched certificates, images purged from registries, blocked DNS/firewalls, or inconsistent volume backups.

Run tests in isolated environments to avoid altering production traffic or overwriting live data.

### 10.2. Testing Tiers

| Tier | Scope | Suggested Frequency |
| --- | --- | --- |
| File verification | Checksums, archive listing, decryption | After every backup or scheduled |
| Config restore | Restore Nginx config and run `nginx -t` | Monthly |
| Service restore | Stand up Nginx/backend stack in test environment | Quarterly |
| Data restore | Restore database/file volumes and validate records | Per RPO/RTO and criticality |
| DR exercise | Simulate host/site loss, shift traffic, measure RTO | Quarterly or after major changes |

Frequencies are suggestions. High-churn or mission-critical systems may require more frequent verification.

### 10.3. PASS Criteria

A restore test passes only when:

- Backups are located, checksums match, and decryption succeeds.
- Configs, secrets, certificates, images, and dependencies are complete.
- Nginx config validation succeeds.
- Backend health/readiness passes.
- Requests through Nginx return accurate statuses and responses.
- TLS chains, hostnames, and expiry are valid when using HTTPS.
- Business data is verified by data owners.
- Completion time meets RTO and recovery point meets RPO.

If files restore cleanly yet the service fails to start, record the drill as FAIL or PARTIAL, never DR success.

## 11. Restoring Nginx Configuration

### 11.1. Pre-Restore Checks

Before overwriting files on a host:

1. Confirm the exact affected environment, host, and virtual host.
2. Record timestamps, symptoms, current revision, and recent changes.
3. Preserve the broken config for investigation; do not destroy evidence.
4. Pick a known-good backup revision and verify checksums.
5. Confirm matching secrets/certificates remain valid.
6. Notify the incident owner and service owners per procedure.

Avoid blindly restoring all of `/etc/nginx` when a single virtual host broke. Pick the smallest restore scope to avoid clobbering valid unrelated edits.

### 11.2. Restoring Host-Installed Nginx

Example extracting an archive to a staging temp directory:

~~~bash
sha256sum -c nginx-config-2026-12-06.tar.gz.sha256
mkdir -p /tmp/nginx-restore
sudo tar -xzf nginx-config-2026-12-06.tar.gz -C /tmp/nginx-restore
~~~

Inspect contents before copying to live paths. Archives built from absolute paths store directory trees differently depending on `tar` flags and versions; inspect with `tar -tzf` and verify exact target destinations.

After placing files in target locations:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo systemctl status nginx --no-pager
~~~

Never run blanket `chown`/`chmod` when includes, certificates, or files have distinct owners. Restore ownership/permissions per manifest and file policies; keep private key read permissions restricted.

### 11.3. Restoring Configs in Docker Compose

For host bind-mounted configurations:

1. Check out a known-good revision of Compose and Nginx configs.
2. Restore secrets/certificates into secure mount paths.
3. Confirm mounted files exist with proper permissions.
4. Validate Compose model and Nginx config.
5. Reload Nginx or recreate containers if image/mount changes require it.

~~~bash
docker compose config
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
docker compose ps
~~~

If the Nginx container is stopped, run validation via a one-off container matching the image/Compose config, then start the service and verify. Never assume `exec` works when containers are stopped.

### 11.4. Post-Restore Verification

- Nginx process/container shows running/healthy.
- `nginx -t` succeeds.
- Critical virtual hosts return expected statuses.
- Upstream addresses and responses are valid.
- TLS certificates match hostnames, chains, and expiry.
- Access/error logs show no unexpected new errors.
- Metrics and health checks return to normal.

Shift traffic back only after mandatory checks pass and the incident owner signs off.

## 12. Recovering an Entire Host or Site

### 12.1. Prepare a Replacement Environment

When a host cannot be repaired rapidly, build a replacement from a tested baseline:

1. Provision a new machine/VM/node in an approved network zone.
2. Install the baseline OS and security updates.
3. Configure hostname, time sync, firewall, and DNS.
4. Install supported Docker Engine/Compose or Nginx package versions.
5. Grant access to registries, secret managers, and backup repositories.
6. Pull release manifests to identify image digests, config revisions, and dependencies.

Never reuse credentials from a host suspected compromised until blast radius is clear. Rotate keys, tokens, SSH credentials, and API secrets before bringing replacement hosts into production.

### 12.2. Restore in Dependency Order

Typical sequence:

1. Networking, DNS, firewalls, routing, and load balancers.
2. Secret manager/KMS or emergency secret provisioning.
3. Databases/object storage/backend persistent data.
4. Application services and health checks.
5. Nginx configs, certificates, and reverse proxies.
6. Monitoring, log shipping, and alerting.
7. Traffic cutover and end-to-end verification.

Exact ordering depends on architecture. Never expose Nginx publicly before backends, certificates, and access policies are ready.

### 12.3. Restoring a Compose Stack

After checking out the right revision and staging secrets:

~~~bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail=200 nginx app
~~~

If services use local builds, build from verified source and scan per policy. In production, pull the exact digest recorded in the manifest; mutable tags may point elsewhere than at backup time.

### 12.4. Shifting Traffic

Before changing DNS or load balancers:

- Verify probes from internal networks and external vantage points.
- Verify TLS/SNI, hostnames, chains, and redirects.
- Verify main routes, authenticated routes, and WebSocket/gRPC if used.
- Confirm backend capacity handles cold-cache traffic spikes.
- Confirm logs/metrics ship and alerts trigger cleanly.

Shift traffic incrementally if infrastructure supports it. Keep the old host isolated or read-only during investigation; never wipe disks/logs until the incident owner authorizes it.

### 12.5. Post-Recovery Actions

Document actual RTO, backup point used, any data loss, manual interventions, encountered errors, and follow-up improvements to shrink future recovery time. Update inventories, manifests, and runbooks if infrastructure details changed.

## 13. Structure of an Operational Runbook

An effective runbook includes these sections:

| Field | Content |
| --- | --- |
| Runbook title | Concise name identifying the incident/task |
| Purpose | Protected service and target outcome |
| Trigger conditions | Specific alert, ticket, or symptoms |
| Scope | Hosts, environments, virtual hosts, upstreams, and dependencies |
| Priority | Severity and escalation criteria |
| Accountable roles | Incident commander, operator, app/data owners |
| Required access | SSH, registry, secret manager, backup repository |
| Safety preconditions | Checks required before making changes |
| Action steps | Commands, ordering, and expected outputs |
| Failure branches | Next actions if a check fails |
| Recovery criteria | Health, statuses, TLS, metrics, and smoke tests |
| Rollback | How to revert to prior state |
| Escalation | When and whom to page |
| Evidence | Logs, timestamps, revisions, and backup IDs |
| Maintenance | Owner, last review date, next drill date |

### 13.1. Incident Severity Levels

Example classification:

- **SEV1:** entire public service unreachable or severe data-loss/security risk.
- **SEV2:** major virtual host group or critical API disrupted, significantly impacting users.
- **SEV3:** localized error with a workaround and limited blast radius.
- **SEV4:** minor issue or operational task causing no outage.

Severity labels and response SLAs must follow organizational policy. When blast radius is unclear, start conservative and adjust severity as evidence arrives.

### 13.2. Operational Rules During Incidents

- One coordinator authorizes production changes during an incident.
- Log timestamps and executors for every significant action.
- Capture pre-change state whenever possible.
- Make one change at a time and verify before proceeding.
- Never delete backups/logs or rotate secrets rashly without assessing impact.
- If results diverge from expectations, stop and escalate; never run commands blindly.

## 14. Sample Runbook: Widespread Nginx 502/504 Responses

### 14.1. Trigger Conditions

Alerts indicate 502/504 ratios breach SLO, multiple virtual hosts fail concurrently, or users report API outages behind Nginx.

### 14.2. Scope the Outage

1. Check alert details, start timestamp, and environment.
2. Determine whether all virtual hosts or a single upstream pool are affected.
3. Check recent deployments/config changes.
4. Capture sample request IDs and error patterns.

### 14.3. Inspect Nginx and Upstreams

~~~bash
sudo nginx -t
sudo systemctl status nginx --no-pager
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
~~~

In Compose:

~~~bash
docker compose ps
docker compose logs --tail=200 nginx app
docker compose exec nginx nginx -t
~~~

Inspect upstream addresses, statuses, and timings. Distinguish connection refused, DNS failure, timeouts, and backend-originated 5xx errors. Never blame Nginx solely from final client status codes.

### 14.4. Recover

- If errors began immediately after an Nginx change, roll back config to a known-good revision, run config validation, and reload.
- If backends are down, recover backends per the application owner's runbook and verify readiness.
- If DNS/networking failed, inspect resolvers, routes, and firewalls before editing upstreams.
- If caused by overload, check capacity, retry amplification, and rate limiting; never raise retries indefinitely.

### 14.5. Closure Criteria

Requests succeed across key virtual hosts, 5xx ratio and latency return to baseline/SLO, upstream health checks pass, logs show no recurring new errors, and the incident owner signs off.

## 15. Sample Runbook: New Nginx Configuration Breaks Service

### 15.1. Trigger Conditions

Post-deploy `nginx -t` fails, reload fails, virtual hosts unexpectedly return 404/5xx, or routes misbehave.

### 15.2. Preserve State

1. Freeze further configuration changes.
2. Record the just-deployed commit/revision and timestamp.
3. Save error logs, `nginx -t` output, and config diffs.
4. Identify affected hosts/instances and whether traffic can shift to healthy peers.

### 15.3. Roll Back

Restore a known-good revision from version control or verified backups. Check includes, certificate paths, and permissions before validating.

~~~bash
sudo nginx -t
sudo systemctl reload nginx
curl -sS -o /dev/null -w '%{http_code}\n' https://app.example.test/health
~~~

Substitute real hostnames and endpoints. In Compose, run `exec` against the running service. Never reload if `nginx -t` reports errors.

### 15.4. Verify and Close Incident

- Affected virtual hosts/routes return expected statuses.
- Upstream statuses and latencies normalize.
- Error logs stop emitting config errors.
- Metrics and synthetic probes confirm service health.
- Incident owner logs the rolled-back revision and schedules the fix.

If rollback fails to restore service, halt changes and escalate to Nginx/application owners; avoid tweaking multiple directives at once, which obscures root cause.

## 16. Sample Runbook: Expiring or Expired Certificate

### 16.1. Confirm the Live Served Certificate

Check expiry on the public endpoint:

~~~bash
echo | openssl s_client -connect app.example.test:443 \
  -servername app.example.test 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates
~~~

Inspect certificate files on the host:

~~~bash
openssl x509 -in /etc/nginx/certs/fullchain.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Verify hostnames appear in SANs, chain validity, and system clock accuracy. A fresh certificate sitting on disk without reloading Nginx still leaves clients receiving the old certificate.

### 16.2. Renew and Deploy

1. Identify the CA/ACME account and domain validation method.
2. Check DNS challenge credentials or HTTP challenge routing.
3. Renew/re-issue certificates via the environment's certificate tool.
4. Verify certificate/key pair, chain, hostnames, and validity dates.
5. Place new files in proper mount/paths with secure permissions.
6. Run `nginx -t`.
7. Reload Nginx.
8. Verify certificates from public endpoints using SNI.
9. Monitor TLS handshake errors and synthetic HTTPS probes.

Never delete old certificates until new certificates are verified live via Nginx. Keep old generations in restricted paths during the rollback window.

### 16.3. If a Private Key Is Compromised

Handle as a security incident:

- Notify security owners and the incident commander.
- Revoke compromised certificates/credentials per CA procedure and assess exposure scope.
- Generate new key pairs and issue new certificates.
- Update secret stores, Nginx mounts, and dependent services.
- Reload, verify new certificates, and rotate related tokens.
- Preserve access evidence and logs; never restore compromised keys from backups.

## 17. Sample Runbook: Loss of an Nginx Host

### 17.1. Trigger Conditions

A host/VM fails to boot or cannot recover within RTO; host storage/networking fails; or the host is quarantined due to suspected compromise.

### 17.2. Coordinate

1. Open an incident and assign an incident commander.
2. Identify affected virtual hosts, APIs, and users.
3. Identify the latest verified backup, image digests, and secret/certificate references.
4. Provision a replacement host and network policies.
5. If compromise is suspected, preserve the old host for forensics and rotate credentials per security direction.

### 17.3. Recover

- Install approved baseline OS/runtime.
- Check out the known-good deployment revision.
- Pull images by digest from the registry.
- Restore persistent data per each data owner's runbook.
- Restore secrets/certificates securely.
- Validate configs and start backends before Nginx.
- Smoke test liveness/readiness, virtual hosts, TLS, and upstreams.
- Enable log shipping, metrics, and alerts before routing traffic.

### 17.4. Cut Over Traffic and Close

Shift partial traffic if possible, monitor statuses/latencies/error rates, then shift full traffic. Update DNS/load balancers per TTLs and procedures. Record cutover timestamp and actual RTO.

Never wipe old hosts, volumes, or snapshots until incident/security owners confirm forensics and evidence preservation are complete.

## 18. Sample Runbook: Suspected Compromise of Backups or Secrets

### 18.1. Indicators

- Unauthorized deletions or retention edits in backup repositories.
- Unusual logins to secret managers/KMS.
- Private keys/tokens found in logs, tickets, or repositories.
- Compromised host or backup agent.

### 18.2. Actions

1. Open a security incident and lock down access.
2. Preserve audit logs, snapshots, and evidence.
3. Isolate suspected accounts/hosts per security guidance.
4. Identify which backups remain trustworthy and when compromise may have begun.
5. Rotate/revoke affected credentials and keys.
6. Restore from immutable backups or backups verified from before compromise.
7. Validate hosts, images, configs, and data before returning to production.

Never restore secrets from old backups without proving those secrets were not exposed. Never delete suspected compromised repositories prematurely, as that can destroy forensics or remaining clean snapshots.

## 19. DR Drills and Evidence Management

### 19.1. Drill Scenarios

Pick one or more scenarios:

- Broken Nginx config post-release requiring rollback.
- Expired certificate or failed renewal automation.
- Backend disconnect causing Nginx 502/504 responses.
- Complete host loss requiring replacement host provisioning.
- Database/file volume needing point-in-time restore.
- Unreachable secret manager or rotated credentials.

Run drills in staging or isolated environments first. Production drills require explicit approvals, blast-radius limits, and clear abort plans.

### 19.2. Record Evidence

Every drill/restore should log:

| Evidence | Content |
| --- | --- |
| Backup ID | Snapshot/archive/repository ID used |
| Revision | Git commit, Compose revision, and image digest |
| Timestamps | Start, each checkpoint, completion |
| Validation results | Checksums, `nginx -t`, health, TLS, smoke tests |
| Data | Recovery point, verified sample record/file counts |
| RPO/RTO | Targets and measured actuals |
| Discrepancies | Failed steps, missing dependencies, wrong permissions or secrets |
| Follow-up actions | Owners, deadlines, and remediations |

### 19.3. Post-Drill Improvements

If recovery exceeds RTO, identify the slowest bottleneck: host provisioning, image pulls, backup decryption, database restore, certificate validation, or DNS cutover. Fix that bottleneck and re-drill to confirm improvement.

Every runbook needs an owner and scheduled review date. Review after major changes like Nginx layout changes, host-to-Compose migrations, CA switches, secret manager swaps, registry migrations, or DNS/LB strategy shifts.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing backups on the same host | Host loss destroys backups too | Keep offsite copies in separate fault domains |
| Backups exist without encryption keys | Unable to decrypt during restore | Maintain independent key escrow and test decryption |
| Backing up only Nginx config | Missing certificates, secrets, images, or backend data | Maintain full inventories and manifests |
| Copying live database data directories | Corrupt/inconsistent backups | Use DB-native tools or supported consistent snapshots |
| Treating containers as durable storage | Data vanishes when containers recreate | Store data in backed-up volumes/storage |
| Not recording image digests | Hard to rebuild exact versions | Record digests and retain images in registries |
| Putting passwords/private keys in scripts | Secrets leak via Git, logs, or process lists | Use secret managers and least privilege |
| Skipping checksum verification | Undetected archive corruption | Generate and verify checksums |
| Relying on green backup job status alone | Fails to prove services boot and run | Run periodic restore tests and DR exercises |
| Testing restores directly over production | Risks corrupting live data | Restore into isolated test hosts/volumes/DBs |
| Restoring whole `/etc/nginx` for one vhost bug | Overwrites valid unrelated edits | Pick minimal restore scope |
| Forgetting DNS/firewalls/load balancers | Restored host runs yet stays unreachable | Inventory dependencies and verify end-to-end |
| Reusing secrets from a compromised host | Security incident repeats | Rotate/revoke before bringing replacement hosts live |
| Never measuring real RTO | Plans miss committed targets | Time every checkpoint during drills |
| Runbooks list commands without expected output | On-call engineer cannot tell when to stop | Include expected results, failure branches, and escalation |

## 21. Scenario Exercises and Solutions

### Exercise 1 — Nginx Backups Succeed Yet Host Is Lost

Backup archives sit on the same filesystem as the Nginx host.

**Answer:** this does not protect against host loss. Replicate backups to an offsite repository or separate fault domain, and verify checksums and restore-account accessibility.

### Exercise 2 — Config Restored Yet Nginx Fails to Start

**Answer:** inspect `nginx -t`, include files, modules, versions, permissions, certificate paths, and secrets. Cross-check manifests against installed binaries; never copy config directories assuming runtime parity.

### Exercise 3 — Database Volume Tarred While Running

**Answer:** never assume that archive is consistent. Use `pg_dump`/native backups, physical backups plus WAL, or DB-supported snapshots; test-restore and inspect data.

### Exercise 4 — Certificate Restored Yet Clients See the Old Certificate

**Answer:** verify Nginx reloaded, listeners/SNI match the right server block, and whether a front load balancer terminates TLS instead. Inspect the live served certificate with `openssl s_client` from a test client.

### Exercise 5 — Replacement Host Runs Nginx Yet Domain Remains Unreachable

**Answer:** check DNS, TTLs, firewalls/security groups, load balancer targets, routing, and certificates. Test from both internal and external networks before shifting full traffic.

### Exercise 6 — Encrypted Backup Found Yet Encryption Key Missing

**Answer:** restore cannot proceed without the decryption key. Maintain independent key escrow/secret management; test key recovery during DR drills and restrict access.

### Exercise 7 — Committed RTO Is 30 Minutes Yet Restore Takes 2 Hours

**Answer:** time every checkpoint to pinpoint bottlenecks: host provisioning, image pulls, DB restore, certificates, DNS, or smoke tests. Optimize slow stages and re-drill; never lower RTO on paper without evidence.

### Exercise 8 — Private Key Suspected Exposed; Latest Backup Contains Same Key

**Answer:** do not restore the old key. Open a security incident, revoke/rotate credentials, generate a new key pair and certificate, update Nginx, and verify TLS and audit logs.

### Exercise 9 — Only One Virtual Host Broken Post-Deploy

**Answer:** preserve evidence and diffs, isolate affected files, restore that vhost's revision if self-contained, run `nginx -t`, and reload. Avoid overwriting all configs when sibling virtual hosts remain healthy.

### Exercise 10 — Restore Test Passes Without Validating Business Data

**Answer:** the result proves only service startup. Data owners must check schemas, sample records/files, integrity, and business read/write flows before marking PASS.

## 22. Backup and Disaster Recovery Checklist

- [ ] Inventory covers Nginx configs, Compose, images, certificates, secrets, backend data, and dependencies.
- [ ] Service owners agreed on RPO/RTO targets.
- [ ] Nginx/Compose sources live in version control.
- [ ] Manifests capture image digests, config revisions, versions, and environments.
- [ ] Offsite backups exist in independent fault domains.
- [ ] Immutable backups/retention locks protect critical systems.
- [ ] Certificates/private keys/secrets are encrypted and separately permissioned.
- [ ] Encryption keys have independent escrow/recovery workflows.
- [ ] Database backups use native tools or consistent snapshots.
- [ ] File volumes are backed up quiesced or via consistent snapshots.
- [ ] Caches and temp data are classified clearly as rebuildable vs. backed up.
- [ ] Backup jobs verify checksums, log outcomes, alert on failures, and monitor backup age.
- [ ] Retention policies are reviewed against business/regulatory needs.
- [ ] Config restores are drill-tested and validated with `nginx -t`.
- [ ] Database/file restores are drill-tested and signed off by data owners.
- [ ] Full host/site rebuilds and traffic cutovers are rehearsed.
- [ ] Runbooks include triggers, owners, required permissions, steps, and expected outputs.
- [ ] Runbooks exist for config rollback, certificates, 502/504, host loss, and secret compromise.
- [ ] Actual RTO is measured and recovery points meet RPO.
- [ ] Evidence, discrepancies, and remediation owners are recorded after every drill.
- [ ] Runbooks and inventories specify owners and next review dates.

## 23. Conclusion

Backups for Nginx must encompass every component required to reconstruct the path from clients to backends: Nginx configurations, deployment artifacts, image digests, certificates/secrets, networking/DNS, and backend-owned persistent data. Each data class requires an appropriate backup method; databases in particular need native tools or supported consistent snapshots.

RPO defines tolerable data loss, while RTO defines target recovery duration. Backup policies need offsite copies, encryption, retention, checksum verification, and isolated restore permissions. A backup is trustworthy only after decryption, restoration, and realistic operational testing.

Runbooks translate DR plans into executable procedures: scope the incident, preserve evidence, restore dependencies in order, validate Nginx/backends/TLS, shift traffic, and record results. Regular drills reveal gaps before real outages occur and prove whether RTO/RPO targets are genuinely achievable.

## 24. References

- [Nginx — Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): configuration structure, validation, and control.
- [Nginx — Controlling Nginx](https://nginx.org/en/docs/control.html): config reloads and graceful shutdown.
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificates, private keys, and TLS configuration.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery and networking across container recreation.
- [Docker — Volumes](https://docs.docker.com/engine/storage/volumes/): volume management and data lifecycle.
- [Docker — Backup, restore, or migrate data volumes](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes): volume backup/restore patterns.
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): consistent logical backups.
- [PostgreSQL — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): WAL archiving and PITR.
- [Restic Documentation](https://restic.readthedocs.io/): encrypted repositories, backups, checks, and retention.
- [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final): contingency planning and system recovery testing.
