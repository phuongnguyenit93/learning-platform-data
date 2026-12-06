# Running Sonatype Nexus Repository in a Container with a Pinned Image Version

## 1. Objectives and Expected Outcomes

Sonatype Nexus Repository manages and distributes artifacts across build and release pipelines: receiving internal packages in **hosted repositories**, fetching external dependencies via **proxy repositories**, and serving consolidated read endpoints via **group repositories**. Nexus supports Maven, npm, Docker registries, and other formats enabled by your version and configuration.

When running Nexus as a container, two distinct components must be managed separately:

- **Nexus container image:** the server software and runtime environment, such as `sonatype/nexus3`. This lesson focuses on selecting and **pinning the image version** for this component.
- **Artifacts stored by Nexus:** JARs, npm packages, Docker/OCI images, and repository metadata. These must survive whenever the Nexus container is replaced.

After this lesson, you will be able to:

1. Distinguish between pinning a **specific version tag** and pinning a **SHA-256 digest**.
2. Run Nexus using `docker run` or Docker Compose with an admin port and persistent storage.
3. Verify which image a container is running, check Nexus readiness, and complete initial login.
4. Perform controlled restarts and image replacements, and diagnose common startup failures without losing data.

All commands use the container name `nexus3`, admin port `8081`, and image `sonatype/nexus3` as examples. **Select an approved version and replace every placeholder before running.** Available tags, digests, memory requirements, CPU architecture support, and upgrade procedures must be checked against documentation for your organization's exact Nexus version.

## 2. Why Pin the Image?

If you specify `sonatype/nexus3:latest` or omit the tag (Docker defaults to `latest`), pulling at two different times can retrieve different software versions. A redeployment, disaster recovery, or test environment rebuild may end up running an unevaluated release.

| Image Reference Style | Illustrative Example | Stability | When to Use |
| --- | --- | --- | --- |
| Mutable tag | `sonatype/nexus3:latest` | Can change over time | Never use for version-controlled Nexus deployments |
| Specific version tag | `sonatype/nexus3:<APPROVED_VERSION>` | Clear version, though technically a registry can still re-point a tag | Minimum step if governance permits |
| Digest | `sonatype/nexus3@sha256:<DIGEST>` | Addresses an exact manifest/index by digest | Preferred when exact image reproducibility is required |
| Tag with digest | `sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>` | Human-readable version plus immutable digest identity | Illustrative format used throughout this lesson |

**When both a tag and a digest are present, the digest determines the exact image content pulled.** The tag helps operators read the configuration, not prove image bytes on its own. A **multi-platform image index** digest can resolve to different per-architecture manifests, so when bit-for-bit consistency across hosts is required, verify both the target platform (`linux/amd64`, `linux/arm64`) and the corresponding digest.

Pinning a digest also **does not guarantee an image is secure on its own**: release provenance, authenticity, CVEs, config changes, and approval policies must still be checked. Treat the Nexus server image like any stateful infrastructure component.

## 3. Preparing the Host and Selecting an Image

### 3.1. Pre-startup prerequisites

- **Docker Engine** installed; if using Compose, **Docker Compose v2** (`docker compose`).
- Sufficient CPU, RAM, disk space, and I/O for the Nexus version and expected artifact volume. Nexus relies on memory, databases, and long-lived storage; never size a host based only on image size.
- Host can pull images from an approved source or an internal registry mirror.
- TCP port `8081` is free. This is the common default port for the Nexus web UI and API.
- Persistent storage location decided. In the examples, Nexus writes data to **`/nexus-data`** inside the container; on the host, a **Docker named volume** `nexus-data` is used.
- Policies defined for initial admin passwords, publish/read permissions, TLS, backups, and monitoring for your target environment.

Using `127.0.0.1:8081:8081` in the commands below exposes Nexus only on the **host's localhost**. For remote access, place a TLS reverse proxy, firewall, and proper hostname in front, or publish ports according to your approved network design.

### 3.2. Finding the right tag and recording the digest

First pick a **real, existing version tag** from the official release channel or internal registry. For example in Bash, replace `<APPROVED_VERSION>` with your approved tag:

```bash
docker pull 'sonatype/nexus3:<APPROVED_VERSION>'

docker image inspect 'sonatype/nexus3:<APPROVED_VERSION>' \
  --format '{{range .RepoDigests}}{{println .}}{{end}}'
```

The `inspect` output will look like `sonatype/nexus3@sha256:...`. Record the digest for the appropriate image/reference after verifying the registry and architecture. In multi-arch environments, inspect the manifest/index with available tooling, such as `docker buildx imagetools inspect` if Buildx is installed.

Set a variable for the commands below:

```bash
# Replace both <APPROVED_VERSION> and <DIGEST> with real values.
export NEXUS_IMAGE='sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>'
docker pull "$NEXUS_IMAGE"
```

In **PowerShell**, the equivalent environment variable syntax is:

```powershell
$env:NEXUS_IMAGE = 'sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>'
docker pull $env:NEXUS_IMAGE
```

Angle brackets `<...>` in examples are placeholders, **not real tags or digests**. Never paste placeholders verbatim into deployment environments. You may point to an internal mirror if the image is synced and approved under internal policy; ensure the repository name and digest match the actual mirrored reference.

### 3.3. Information to include in change records

An auditable deployment record should capture:

| Field | Example Value to Record |
| --- | --- |
| Image repository | `sonatype/nexus3` or approved internal registry |
| Version tag | `<APPROVED_VERSION>` |
| Full digest | `sha256:<DIGEST>` |
| Architecture | `linux/amd64` or verified target platform |
| Data volume | `nexus-data` mounted at `/nexus-data` |
| UI/API port | `127.0.0.1:8081` on host |
| Verification status | Version, startup logs, API/web, backup/restore test |
| Approval source | Release notes, organizational security/upgrade review |

This clearly separates changes to the **Nexus server version** from changes to **repositories and artifacts** managed inside Nexus.

## 4. Method 1: Launching Directly with Docker

The commands below target **Bash on Linux/macOS/WSL** and assume `NEXUS_IMAGE` was set in Section 3. To avoid container name and port conflicts, **choose either `docker run` or Compose in Section 5**—do not run both concurrently on the same host.

### 4.1. Create the volume and run the container

```bash
docker volume create nexus-data

docker run -d \
  --name nexus3 \
  --restart unless-stopped \
  --stop-timeout 120 \
  -p 127.0.0.1:8081:8081 \
  --mount type=volume,source=nexus-data,target=/nexus-data \
  "$NEXUS_IMAGE"
```

Explanation of options:

| Option | Role |
| --- | --- |
| `--name nexus3` | Container name for logs, inspect, and administration |
| `--restart unless-stopped` | Instructs Docker to restart the container automatically under this policy |
| `--stop-timeout 120` | Grants the process extra time for graceful shutdown before forced kill |
| `-p 127.0.0.1:8081:8081` | Binds the web UI/API to localhost only; avoids public exposure |
| `--mount type=volume,.../nexus-data` | Persists data beyond the container lifecycle |
| `"$NEXUS_IMAGE"` | Uses the pinned version/digest reference instead of `latest` |

The container image is replaceable during upgrades; the **data volume must exist independently**. Never store artifacts solely inside the container's writable layer. Without mounting `/nexus-data`, removing the container can destroy data written to its ephemeral layer.

### 4.2. When to use a bind mount

You can use a bind mount such as `/srv/nexus/data:/nexus-data` if your team manages the host filesystem directly. When doing so, permissions must match the actual UID/GID used inside the image. The `sonatype/nexus3` image commonly runs Nexus as UID/GID `200:200`, though you must **verify the pinned image** and current deployment setup before setting ownership.

Example approach on Linux:

```bash
# Run only after verifying the UID/GID of your selected image.
sudo mkdir -p /srv/nexus/data
sudo chown -R 200:200 /srv/nexus/data

# Replace --mount type=volume,... in docker run with:
# --mount type=bind,source=/srv/nexus/data,target=/nexus-data
```

On Docker Desktop for Windows, named volumes are generally simpler than bind-mounting Windows drives. With SELinux or Podman, mounts may also require appropriate security labels. Never use `chmod 777` to work around permission errors.

## 5. Method 2: Using Docker Compose for Versioned Deployment Config

Compose fits well when storing deployment config as infrastructure code, reviewing changes, and reproducing runs consistently.

### 5.1. `compose.yaml` file

```yaml
services:
  nexus:
    image: $NEXUS_IMAGE
    container_name: nexus3
    restart: unless-stopped
    stop_grace_period: 120s
    ports:
      - "127.0.0.1:8081:8081"
    volumes:
      - nexus-data:/nexus-data

volumes:
  nexus-data:
```

Create an `.env` file **in the same Compose project directory**, replacing both placeholders with your approved version and digest:

```dotenv
NEXUS_IMAGE=sonatype/nexus3:<APPROVED_VERSION>@sha256:<DIGEST>
```

Here `.env` holds only the **image reference**, not passwords. Docker Compose can also read variables from the shell environment; make sure the effective value matches the approved configuration.

### 5.2. Validate and launch

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
```

`docker compose config` validates YAML syntax and shows the interpolated image reference. If `NEXUS_IMAGE` is missing or still has placeholders, fix it before running `pull` or `up`. `docker compose up -d` starts the service; the named volume preserves data across container recreations within the same project/volume.

**Note on volume naming:** Docker Compose usually prefixes volume names with the project name, e.g., `<project>_nexus-data`, whereas `docker run` in Section 4 uses `nexus-data` directly. When switching between `docker run` and Compose, identify **the exact volume holding existing data** first to avoid launching Nexus against an empty volume and thinking repositories were lost. Never run two containers against the same Nexus data concurrently.

If operations require Compose to reuse an **existing volume** named `nexus-data`, declare it explicitly:

```yaml
volumes:
  nexus-data:
    external: true
    name: nexus-data
```

With `external: true`, the volume must already exist. This is an **alternative** to the first template's `volumes` block; do not put two `volumes` blocks with the same key in one YAML file.

## 6. Verifying Nexus Has Started and Is Ready

### 6.1. Inspect container and logs

```bash
docker ps --filter 'name=nexus3'
docker logs --tail 100 nexus3
```

To follow startup progress:

```bash
docker logs -f nexus3
```

A container status of **Up** only tells you the main process is running; Nexus may still be initializing storage, the database, or the web application. Readiness time depends on configuration, dataset size, and host resources. Never treat `docker ps` alone as a sufficient readiness check.

Test the endpoint via localhost:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP %{http_code}\n' \
  http://127.0.0.1:8081/
```

You can also query the REST status endpoint if enabled and permitted for your version:

```bash
curl --silent --show-error \
  http://127.0.0.1:8081/service/rest/v1/status
```

An HTTP response from the web UI (page or redirect) confirms the server is reachable; thorough readiness checks also inspect status endpoints, logs, and actual repository operations. HTTP `401/403` on an API endpoint may reflect auth policy, while `connection refused` typically points to process startup, ports, or network mapping. Never infer full health from a single HTTP code out of context.

### 6.2. First-time login

Open **`http://127.0.0.1:8081/`** on the host. On Nexus Repository 3 images using default initial password generation, the random initial password for `admin` is typically saved in `/nexus-data/admin.password`. On Docker:

```bash
docker exec nexus3 cat /nexus-data/admin.password
```

This file may no longer exist once initial setup is completed or if password management is configured differently in your release. Read the password only from a trusted admin workstation, and **never place it in CI logs, Git commits, public tickets, or shared screenshots**.

In the first-run wizard, set a strong password, review anonymous access, and configure according to organizational policy. Next, create dedicated service accounts and scoped roles for CI publishing, developer dependency reads, and deployment pulls. Never share `admin` credentials across pipelines.

### 6.3. Verify container image and mounts

```bash
docker inspect nexus3 --format '{{.Config.Image}}'
docker inspect nexus3 \
  --format '{{range .Mounts}}{{println .Type .Name .Destination}}{{end}}'
docker image inspect "$NEXUS_IMAGE" --format '{{.Id}}'
```

`.Config.Image` reports the image reference passed when creating the container. `.Id` is the local image ID, which is **not identical** to the registry manifest digest in every context. Cross-check the pinned reference, manifest/digest, and architecture when auditing image provenance.

The mount must target `/nexus-data` and point to the intended volume. Inspect the volume via `docker volume inspect <ACTUAL_VOLUME_NAME>`. With Compose, confirm the actual volume name from `inspect` output rather than guessing.

## 7. Preserving Data Across Restarts and Container Replacements

Nexus stores long-lived operational data at `/nexus-data`. Depending on version and configuration, this includes repository data, blob stores, config, and internal database files. If using an external database or object storage for blobs, those dependencies must be managed alongside the deployment.

### 7.1. Controlled restart

```bash
docker restart nexus3
docker logs --tail 100 nexus3
```

After restarting, test the web UI/API, a sample repository, and downloading a previously published artifact. In a learning environment, create a test repository, publish a non-sensitive artifact, restart, and verify you can still download the exact asset.

Restarting is **not** a complete backup test. To prove recoverability, restore data into an isolated environment and verify artifact checksums/digests.

### 7.2. Stopping the service while preserving data

With `docker run`:

```bash
docker stop nexus3
docker start nexus3
```

With Compose:

```bash
docker compose stop
docker compose start
```

`docker compose down` removes project containers and networks but **does not delete named volumes** by default, whereas `-v` explicitly deletes volumes. In environments holding real data, **never run `docker compose down -v` or `docker volume rm`** unless an approved data destruction with verified backups is intended.

Never run two independent Nexus processes writing to `/nexus-data` simultaneously. If building HA, follow the exact architecture, licensing, database, and storage backend supported by Sonatype for your version; sharing one Docker volume does not create a safe cluster.

## 8. Post-Initialization Resources, Networking, and Security

### 8.1. CPU, memory, disk, and JVM

Nexus needs adequate time and resources for startup, indexing, metadata handling, proxy caching, cleanup, and backups. For real environments:

- Provision CPU/RAM matching Nexus version docs and expected concurrent load.
- Set JVM heap/direct memory sizing policies when tuning is needed; never copy legacy flags without checking the active Java/Nexus versions inside the image.
- Monitor volume/blob store capacity and I/O, storage latency, CPU/RAM usage, error logs, and repository health.
- Configure container resource limits carefully: setting memory limits too low can trigger OOM kills and restart loops.
- Ensure backup processes maintain consistency between metadata/database and blob stores.

The Nexus image packages vendor-released software; do not manually overwrite the JDK or edit files inside a running container to "patch" versions. To upgrade the server, deploy a newly approved image following Section 9.

### 8.2. Separating the UI port from Docker registry ports

Port `8081` is typically for the Nexus UI and REST API. When using **Docker hosted/proxy/group repositories**, Docker clients may require a dedicated **Docker connector** port/hostname or matching reverse proxy routing. Do not assume you can `docker push` to a Maven/npm-style URL like `http://host:8081/repository/docker-hosted/`.

Expose additional Docker registry ports only after configuring the connector in Nexus, container port mappings, TLS, DNS hostnames, and firewalls. Maven/npm package endpoints normally live under `/repository/<repo-name>/`, whereas Docker registries follow separate client conventions.

### 8.3. Attack surface controls

- Enforce **TLS** via a properly configured reverse proxy/ingress whenever Nexus serves other hosts; localhost bindings in examples block external traffic.
- Scope read, publish, delete, and repository admin privileges per group/user or service account.
- Keep secrets out of `compose.yaml`, image references, and source code. Use an approved secret manager or secure config mechanism.
- Separate releases/snapshots, hosted/proxy/group repos, and cleanup/retention policies by purpose.
- Enforce artifact protection, upstream allowlists, and vulnerability/signature scanning per policy; **pinning the server image** does not replace supply-chain controls for artifacts stored inside Nexus.

## 9. Upgrading Nexus When the Image Is Pinned

Pinning versions turns upgrades into scheduled, auditable events. It does not mean staying on one version forever; track security advisories and compatibility to update in a controlled manner.

### 9.1. Upgrade preparation

1. Review release notes, Java/JVM changes, database changes, plugin compatibility, and **supported upgrade paths** between current and target versions.
2. Check free disk space and the health of storage, databases, maintenance tasks, and upstream connectivity.
3. Take a **consistent backup of data and metadata** per Nexus docs for your version, including required configs/secrets and external DB/storage backends. Test restore before changing anything.
4. Prepare the new version tag + digest, verify provenance, and log the change record. Test startup/upgrade in staging with a representative data copy when appropriate.
5. Schedule a maintenance window and define rollback criteria anchored in a verified backup.

### 9.2. Updating the image in Compose

Update `NEXUS_IMAGE` in `.env` to the **newly approved tag + digest**, then run:

```bash
docker compose config
docker compose pull
docker compose up -d
docker compose ps
docker compose logs --tail 100
```

Once recreated, verify logs, UI/API, application version, repositories, and representative assets for Maven, npm, or Docker. Check background/metadata tasks and CI resolve/publish flows in the appropriate environment. **Existing data continues to be used through the configured volume or storage backend**—never copy data by manually editing container filesystems.

Changing an image reference in a shell script for an already-created `docker run` container **does not swap the running container's image**; you must stop and recreate the container with the new reference while keeping the same volume and configs. Compose makes this declarative replacement cleaner.

### 9.3. Why you cannot roll back solely by switching back to the old tag

A newer Nexus release may **migrate metadata, database schemas, or storage formats** on startup. Pointing an older image back at data already upgraded by a newer release may be unsupported and corrupt data. Rollback plans must rely on a **consistent pre-upgrade backup/snapshot** and a supported restore procedure paired with the matching old image. Never attempt an ad-hoc downgrade directly against live production data.

## 10. Container Troubleshooting Matrix

| Symptom | Common Causes | Verification and Fix |
| --- | --- | --- |
| `docker pull` reports manifest/tag not found | Wrong tag, digest mismatch with reference/registry, missing platform manifest | Verify actual tag, registry name, digest, and architecture via inspect/registry tools |
| Container exits immediately or crash-loops | Startup error, bad env vars, data or resource issue | `docker logs nexus3`, `docker inspect nexus3`, check OOM/disk/permissions |
| `bind: address already in use` | Host port 8081 already occupied | Identify conflicting process/port mapping and choose an available address/port |
| Nexus cannot write `/nexus-data` | UID/GID or bind mount permissions wrong; read-only volume | Check pinned image's user, host/volume ownership, permissions, and SELinux labels |
| UI unreachable even though container is Up | Nexus still booting, wrong port map, host firewall/proxy | Watch startup logs, curl localhost on host, verify `docker port nexus3` |
| Remote connections fail | Port mapped only to `127.0.0.1` | Place behind a TLS reverse proxy or publish ports per network architecture |
| After restart Nexus looks brand-new | Mounted wrong volume or no persistent mount configured | Check `docker inspect` `Mounts`, match actual volume name and backups |
| Cannot read `admin.password` | Initial setup already finished, different path/volume, or version differences | Check initialization status, active volume, and supported password reset steps |
| CI pulls Maven fine but `docker push` fails | Missing Docker hosted connector, wrong endpoint/TLS/permissions | Inspect Docker repo connector, port mapping, hostname, and service account roles |
| Data incompatible after upgrade | Skipped supported upgrade path or failed migration | Halt changes, preserve logs/evidence, restore from consistent backup per guide |

When failures occur, isolate the **failing layer** first: image/registry → container runtime → mount/storage → Nexus process → API/registry endpoint → permissions and CI/CD. Avoid deleting volumes, blobs, or databases for a "clean restart" before identifying the root cause.

## 11. Configuration Verification Scenarios

**Scenario A: A team uses `sonatype/nexus3:latest` in Compose. A month later, staging rebuilds and the Nexus version changes unexpectedly.** What must be fixed?

**Answer:** Pin an approved version tag and preferably a digest; record the architecture, store the reference in version-controlled config, and update intentionally after compatibility review.

**Scenario B: Someone ran `docker run` without mounting `/nexus-data`, then removed the container to recreate it with a newer image.** What is the risk?

**Answer:** Data written inside the old container's writable layer may be lost. Always use a named volume, bind mount, or supported persistent backend from the start, plus consistent backups before changes.

**Scenario C: One Compose deployment used volume `demo_nexus-data`; an operator later starts a container with `nexus-data` and sees an empty repository list.** Are artifacts definitely lost?

**Answer:** Not necessarily. The two volume names likely point to separate storage directories. Inspect actual mounts on the old and new containers, list Docker volumes, and check backups before acting.

**Scenario D: The Nexus container reaches `Up` status, but REST status has not returned the expected response yet.** What is the next step?

**Answer:** Check logs and allow startup/migration to finish, then check readiness/API with appropriate permissions, disk space, and memory. Container `Up` does not mean the application is ready to serve artifacts.

**Scenario E: After an image update, the new Nexus release ran database migrations. Can you simply switch back to the old image tag against the current volume for a quick rollback?**

**Answer:** Not safely by default. Check downgrade support policies; normally you must roll back using a consistent pre-upgrade backup/snapshot rather than attaching an older image to migrated metadata.

## 12. Practice Completion Checklist

- [ ] Nexus image comes from an approved source, with example tags replaced by a **specific version** and recorded **SHA-256 digest**.
- [ ] `docker compose config` or `docker inspect` verified to confirm image reference, mounts, and ports.
- [ ] `/nexus-data` is backed by a persistent volume/storage with proper ownership and permissions.
- [ ] Container starts without blocking errors in logs; UI/API are ready and login succeeds.
- [ ] Initial admin password handled securely; CI and user access roles are separated.
- [ ] Tested container restart and confirmed a sample asset remains downloadable.
- [ ] Backup/restore plan and upgrade path verified before changing digests in production.

**Key takeaway:** Running Nexus in a container only packages the **server software**. Pin the image by **specific version tag + digest**, keep data in `/nexus-data` or a persistent backend, verify post-startup readiness, and upgrade only with a consistent backup and recovery plan. Only then can Nexus serve as a reliable artifact repository for Maven, npm, Docker registries, and CI/CD pipelines.
