# Running Locally with Containers and Pinning Versions

> **Chapter:** Practice Environment  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning context:** Design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal correlation, permissions, and provisioning to analyze system incidents.

In Grafana hands-on labs, an environment that starts easily, can be torn down and rebuilt, and behaves consistently across machines lets learners focus on querying and investigation. **Containers** fit this purpose well: the Grafana application and its dependencies are packaged in an image, while runtime configuration, access ports, and storage locations are declared explicitly. To make lab steps reproducible, you need to **pin the image version**, persist data outside the container lifecycle, and verify connectivity to metrics, logs, and traces sources.

After this lesson, learners can decide when to run Grafana locally via containers, stand up an instance with Docker Compose, distinguish version tags from image digests, verify the running version, preserve data across container recreation, and recognize the limits of a local Grafana instance when connecting Prometheus, Loki, and Tempo.

## 1. When Should You Choose Containers?

| Option | Best Fit When | Considerations |
|---|---|---|
| **Docker/Podman and Compose** | Practicing on a personal machine, needing fast rebuilds, sharing configs among members | Requires a container runtime; must understand volumes, networks, ports, and images |
| Direct OS installation | Wanting Grafana as a system service, needing tight host integration | Per-machine installation/updates and dependency conflict handling |
| Organization-managed Grafana instance | Focusing on dashboards, Explore, and shared data | Requires access permissions; no direct control over version and data sources |
| Kubernetes or managed services | Practicing distributed operations, automated deployment, production models | Introduces extra components beyond what is needed to learn initial panels |

**Choice for this lesson:** a Grafana container managed via **Docker Compose** on a personal machine. It is sufficient to practice login, Explore, panels, variables, transformations, dashboards, basic permissions, and saving configuration. When real metrics/logs/traces are needed, add or connect the corresponding data sources; Grafana **does not automatically generate application data** merely because the container is running.

### Prerequisites

- A machine with Docker Engine and the **Docker Compose V2** plugin (or an equivalent platform providing both). On Windows/macOS, Docker Desktop is usually the simplest setup; on Linux, Engine and the Compose plugin can be used.
- Permission to run containers, pull images, and access localhost ports. The machine needs sufficient resources for Grafana plus additional data sources if running the full stack.
- Familiarity with terminal usage, basic YAML syntax, and the meaning of `image`, `ports`, `environment`, and `volumes`.
- A **specific Grafana version** tested by the learning group; for example, `12.0.0` in the examples below is a **fixed baseline for practice**, not necessarily the latest release or the security-recommended version at deployment time.
- If using Prometheus, Loki, or Tempo, you must know the actual address of each service and prepare queryable test data.

Check tools before creating the environment:

~~~console
docker version
docker compose version
docker info
~~~

`docker version` reports client/server versions, `docker compose version` verifies the plugin, and `docker info` confirms whether the Docker Engine is running and your account has permission to connect. If a command reports it cannot connect to the daemon, start the runtime or fix access permissions before attempting to start Grafana.

## 2. Understanding Three Things to Pin and One Thing to Keep

A reproducible experiment requires distinguishing:

| Component | Example | Meaning |
|---|---|---|
| **Image repository** | `grafana/grafana` | Registry path hosting the Grafana image |
| **Version tag** | `12.0.0` | Explicit version name specified when pulling the image; clearer than `latest` |
| **Image digest** | `sha256:...` | Content hash identifying the image manifest; pin by digest to match the exact artifact |
| **Data volume** | `grafana-data` | Preserves the database, dashboards, and internal data Grafana stores at `/var/lib/grafana` |

For example, `grafana/grafana:12.0.0` specifies an **exact version tag**; it prevents the version from drifting as `latest` does. However, a tag can in principle be repointed by the publisher to another image. When strict reproducibility across machines or CI pipelines is required, use a **digest obtained from a verified registry**. Even when pinning by digest, still document the CPU architecture and runtime options that affect behavior.

Do not confuse **pinning the application version** with **persisting data**: pinning a tag does not prevent losing dashboards if data is stored inside the container's ephemeral filesystem. Conversely, a volume preserves data but does not guarantee dashboards remain compatible across arbitrary Grafana upgrades.

## 3. Local Single-Container Grafana Model

~~~mermaid
flowchart LR
    B["Browser on learner machine"] -->|"http://127.0.0.1:3000"| G["Grafana container"]
    G <-->|"stores config, dashboards"| V[("Named volume: grafana-data")]
    G -.->|"Prometheus query API"| P["Prometheus (if present)"]
    G -.->|"LogQL"| L["Loki (if present)"]
    G -.->|"TraceQL / trace API"| T["Tempo (if present)"]
~~~

The diagram highlights two boundaries:

1. **Access boundary:** Grafana port `3000` is exposed only on the `127.0.0.1` loopback of the container host; this is appropriate for personal machine labs.
2. **Storage boundary:** the volume mounted at `/var/lib/grafana` exists independently of the container. Recreating the container does not delete the volume unless the user explicitly asks to remove volumes.

The dashed lines to Prometheus, Loki, and Tempo exist only when you **have deployed or have access to** those services. Do not test metrics dashboards assuming a newly installed Grafana already contains business metrics.

## 4. Writing Docker Compose with a Pinned Image

Create a dedicated lab directory, such as `grafana-lab/`, and create `compose.yaml` with:

~~~yaml
services:
  grafana:
    image: grafana/grafana:12.0.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SERVER_HTTP_PORT: "3000"
      GF_SECURITY_ADMIN_USER: "admin"
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:?Set a local Grafana admin password}
    volumes:
      - grafana-data:/var/lib/grafana

volumes:
  grafana-data:
~~~

**Configuration breakdown:**

- `services.grafana.image` selects an exact Grafana tag for the exercise. This is the Grafana image; it does **not** include Prometheus/Loki/Tempo.
- `restart: unless-stopped` restarts the container according to Docker policy after service/runtime startup; manual stops are respected per policy behavior.
- `"127.0.0.1:3000:3000"` maps the host port to the container port while restricting access to the local machine. If host port `3000` is already occupied, change it to `"127.0.0.1:3300:3000"` and access via `http://127.0.0.1:3300`.
- `GF_SECURITY_ADMIN_USER` and `GF_SECURITY_ADMIN_PASSWORD` configure the initial admin account. For an existing Grafana database created earlier, changing the password environment variable may **not reset the password** of the existing account; use the appropriate reset mechanism when needed.
- `grafana-data:/var/lib/grafana` uses a **named volume**, letting Docker manage storage independently of the container. On a personal machine, this reduces file ownership permission issues compared to a host bind mount.

### Providing the Lab Password

Compose requires the `GRAFANA_ADMIN_PASSWORD` environment variable. You can supply it via shell environment or a local `.env` file in the lab directory:

~~~dotenv
GRAFANA_ADMIN_PASSWORD=<your-custom-lab-password>
~~~

Replace the `<...>` placeholder with an actual secret value **before running**. The `.env` file and any secret-containing files must be excluded from Git; do not use production passwords in a learning environment. Compose substitutes the value into the container environment, where it may appear in configuration/inspection outputs, so this approach fits a **local lab**, not production secret management. For sensitive environments, use a secret mechanism appropriate to your platform.

Note: the top-level `version:` field in Compose YAML is unnecessary in Compose V2; **it does not pin the Grafana version**. The Grafana version is selected via the `image` field.

## 5. Running and Verifying the Environment

From the directory containing `compose.yaml`, run in order:

~~~console
docker compose config --images
docker compose pull grafana
docker compose up -d
docker compose ps
docker compose logs --tail=80 grafana
~~~

`config --images` shows the image resolved by Compose from the configuration file; `pull` downloads the image before starting; `up -d` starts the container in the background; `ps` checks status and port mappings; `logs` confirms Grafana startup progress or uncovers write permission, configuration, or database errors.

Next, open **`http://127.0.0.1:3000`**. Log in with user `admin` and your configured password, and verify the UI loads. You can check the health API from the host:

~~~console
curl http://127.0.0.1:3000/api/health
~~~

A valid response typically contains `database`, `version`, and `commit` details. On Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`; you can also open the health URL directly in a browser or use `curl.exe`.

**Success criteria:** the container is running, the web UI is reachable, the health endpoint responds, and the displayed version matches the selected tag. Merely seeing the container in `docker ps` is **not enough** to conclude Grafana is ready to serve queries.

### Checking the Actual Image Version

Inspect the image and version used by the running container:

~~~console
docker compose images
docker image inspect grafana/grafana:12.0.0 --format '{{index .RepoDigests 0}}'
~~~

The second command returns a reference like `grafana/grafana@sha256:...` if a RepoDigest was recorded after pulling. **Do not invent or copy a digest from an example**: obtain the digest from the image/registry you are actually using. You can replace the tag in Compose with the verified digest reference, following this pattern:

~~~yaml
services:
  grafana:
    image: grafana/grafana@sha256:<verified-digest>
~~~

This is an **illustrative configuration snippet**, not a complete Compose file, and cannot run until the placeholder is replaced with a real digest. When supporting both `amd64` and `arm64`, verify whether the digest represents a multi-architecture manifest or a single-platform image to avoid pinning an image that runs on only one architecture. Document both the tag and digest in environment notes for clear versioning, auditing, and reproduction.

For a short lab, a **full version tag** is already a major improvement over `latest`. For submissions used to compare results or automated deployments, prefer a digest after verifying the upstream publisher.

## 6. Preserving Dashboards, Users, and Data Sources Across Container Recreation

Grafana typically stores dashboards, users, UI-created data source configurations, and other metadata in its internal database. In common local setups, SQLite resides under `/var/lib/grafana`. Mounting a volume at this path preserves state when the container is replaced.

**Self-test you can run:**

1. Log in to Grafana, create a test folder or dashboard, and save it.
2. Run:

   ~~~console
   docker compose down
   docker compose up -d
   ~~~

3. Log back in and verify the folder/dashboard still exists.

`docker compose down` removes containers and Compose-created networks while **preserving named volumes** by default. By contrast:

~~~console
docker compose down -v
~~~

This command **deletes named volumes declared in Compose**, including the Grafana data volume in this example. Use it only when intentionally resetting the lab and accepting loss of unsaved/unbacked-up state. Similarly, avoid deleting volumes in Docker Desktop or running global volume prune commands without checking data scope.

**Important distinction:** if the same container is running, `docker compose restart` only restarts the process/container and does not prove data survives **container recreation**. The `down` followed by `up -d` test is better suited to verify the volume mount.

### Named Volume or Bind Mount?

| Storage Method | Advantages | Considerations |
|---|---|---|
| `grafana-data:/var/lib/grafana` | Clean, works well with Docker Desktop, fewer host directory permission errors | Inspection/backup requires Docker tooling or dedicated backup steps |
| `./grafana-data:/var/lib/grafana` | Files visible directly in project, easy to inspect with host tools | May hit UID/GID or write permission errors; easy to accidentally commit DB/secrets |
| No volume mounted | Very fast to spin up for strictly disposable demos | State may be lost when the container is removed/recreated |

For multi-session labs, choose a **named volume** and back it up before upgrading or resetting the environment. If moving to file-based provisioning, dashboard and data source definitions are partly managed declaratively, yet the internal database and other runtime state must still be accounted for.

## 7. Connecting the Grafana Container to Metrics, Logs, and Traces Sources

Running Grafana successfully only provides the **UI**. Labs covering Explore, panels, variables, transformations, and correlating the three signal types require real data sources:

| Data Source | Purpose | Example URL **When Sharing a Compose Network** |
|---|---|---|
| Prometheus | PromQL for reading metrics and time series | `http://prometheus:9090` |
| Loki | LogQL for filtering and searching logs | `http://loki:3100` |
| Tempo | Finding traces and inspecting spans | `http://tempo:3200`, if Tempo is configured to listen on this HTTP port |

These URLs assume services named `prometheus`, `loki`, and `tempo` exist, are configured on the right ports, and share a **Docker network** with Grafana. The single-service `grafana` example earlier **does not create** those backend data source services.

### Why Does `localhost` Usually Fail?

Inside the Grafana container, `localhost` / `127.0.0.1` points to **the Grafana container itself**, not the host machine and not the Prometheus container. Therefore:

- If Prometheus runs in the **same Compose project/network**, use the service name address, such as `http://prometheus:9090`.
- If Prometheus runs **on the host** and you use Docker Desktop, you can try `http://host.docker.internal:9090`, provided the source allows container access.
- On Docker Engine on Linux, `host.docker.internal` may not exist by default; an explicit `host-gateway` mapping or network-appropriate address must be configured separately.
- When connecting to a shared system, enter the real endpoint and handle TLS/credentials per organizational policy.

After declaring a data source in the Grafana UI, click **Save & test** (or the equivalent action in your version), open **Explore**, and run:

~~~promql
up
~~~

`up` is Prometheus's metric for target scrape success. If the query returns data, it confirms the **Grafana → Prometheus → scraped data** path works, not that the target application is fully healthy. If no Prometheus or targets exist yet, seeing no `up` series is expected in an environment missing a data source.

For Loki, verify logs and valid labels exist before writing LogQL. For Tempo, traces must have been sent by an instrumented app/collector; adding a Tempo data source **does not generate traces**. Data with consistent service, environment, and trace ID labels makes metrics–logs–traces correlation lessons much more meaningful.

### Should Prometheus, Loki, and Tempo All Run in One Compose File?

Yes, if the lab requires a fully self-contained observability environment. However, each system has its own **startup, ingestion, and storage configuration**, so adding their images without valid configs will not guarantee data appears. When expanding the stack:

1. Pin **each image version** independently rather than pinning only Grafana.
2. Explicitly define configuration files, networks, storage, and sample data sources for each service.
3. Keep host-published ports to a minimum and configure internal addresses from Grafana.
4. Check schema/configuration compatibility across each component version and the telemetry emission pipeline.
5. Record the verified tags/digests so learners run the exact same version set.

Do not assume all versions of Grafana, Prometheus, Loki, and Tempo are mutually compatible simply because they were pulled on the same day.

## 8. Pinning Versions for Reproducible Practice

### Levels of Pinning

| Declaration | Reproducibility | Notes |
|---|---|---|
| `grafana/grafana:latest` | Low | Pulled image may change over time |
| `grafana/grafana:12` or `:12.0` | Not strict enough | Track tags can advance to newer patch releases |
| `grafana/grafana:12.0.0` | Good for labs | Fixes a specific release name; still requires watching for tag updates |
| `grafana/grafana@sha256:...` | Stricter | Selects the exact verified artifact by digest; still note CPU architecture and runtime config |

**Practice rule:** choose a version from an official release verified against the lesson content, record the tag or digest in the lab documentation, and change versions only through intentional updates. Do not assume an illustrative version like `12.0.0` is the latest; verify current releases and security support at actual deployment time.

### Writing an "Environment Manifest"

To help a learning group achieve consistent results, record the following directly in the lab guide or a team-managed environment file:

- **Grafana:** image, tag/digest, edition, and architecture constraints if any.
- **Container runtime:** Docker Engine and Docker Compose V2 versions used.
- **Configuration:** Compose project name, host ports, volume type, required environment variables **without recording secrets**.
- **Data sources:** data source types, internal endpoints, versions of Prometheus/Loki/Tempo if part of the lab, and available sample data.
- **Exercise features:** any plugins and versions required by panels, variables, transformations, or trace links.

That way, when a learner reports "panel shows no data," an instructor can quickly rule out image drift or pipeline differences before debugging queries.

## 9. Controlled Upgrades and Downgrades

Version pinning does not mean staying on an old version forever. Older releases may contain bugs or reach end-of-support; upgrade systematically after reviewing release notes, plugin compatibility, and data schemas.

Recommended workflow:

1. **Record the current version** (tag/digest), data sources, key plugins, and dashboard state.
2. **Back up data** before upgrading. For SQLite, ensure a consistent copy; a simple lab option is stopping Grafana before backing up the volume/database per your storage procedure.
3. **Test the upgrade on a lab copy** or staging environment. Update only the `image` field in Compose to the target tag/digest.
4. Run `docker compose pull grafana` then `docker compose up -d`. Read logs and verify the UI, health endpoint, dashboards, variables, and data sources.
5. Re-test one metrics query, one logs query, and one trace if the lesson uses all three signals.
6. Roll out the new version set to the shared lab only after exercise outcomes are verified.

**Caution on rollbacks:** the application may upgrade database schemas on first startup. Simply reverting the tag to an older version may **fail** to restore an older database schema. Use a compatible backup and verify the restore procedure in a test environment.

A valid upgrade must also account for plugins, provisioning, and data source configs; these can alter dashboard behavior even when queries remain unchanged.

## 10. Common Errors and Isolation Steps

| Symptom | Common Cause | How to Check |
|---|---|---|
| Cannot open `127.0.0.1:3000` | Container not running, crashed, port occupied, or wrong mapping | `docker compose ps`, `docker compose logs grafana`, check host ports |
| Compose reports missing password variable | `GRAFANA_ADMIN_PASSWORD` not set | Check shell env / `.env` file and Compose working directory |
| Login fails after changing password in `.env` | Database already initialized from prior run; account keeps old credentials | Check account configuration and appropriate password reset procedure |
| Dashboards lost after container recreation | No volume, wrong mount path, or `down -v` was executed | Check `volumes` and backup data |
| Write permission errors in `/var/lib/grafana` | Incompatible volume/bind mount permissions | Inspect logs; check write permissions of container UID |
| Data source pointing to `localhost:9090` fails | `localhost` resolves to the Grafana container | Use the Docker service name or appropriate host address |
| Prometheus data source connects but panel is blank | No target/metrics yet, wrong query, labels, or time range | Test `up` and simple queries in Explore |
| Logs/traces not found | Ingestion pipeline unconfigured, missing data, or wrong filter | Check ingestion, time range, and labels/trace IDs at source |
| Different machines display different behavior | Using `latest`, mutable tags, differing configs or data sources | Compare digests, images, Compose config, and environment manifest |
| Dashboards break after upgrade | Schema, plugin, or provisioning incompatibility | Inspect logs/release notes and restore from backup if needed |

When troubleshooting, follow the order: **runtime → container → Grafana HTTP/health → data source → query/data → panel**. This separates container runtime issues from query errors or missing telemetry emission.

## 11. Capstone Practice: A Disposable and Rebuildable Environment

**Task:** stand up a local Grafana with a pinned image, create a minimal dashboard, prove data survives container recreation, and record the exact running version.

### Steps

1. Verify `docker version` and `docker compose version` work.
2. Prepare `compose.yaml` as shown in Section 4; set a private password outside source code. Ensure the image uses a **full version tag** or **real digest**.
3. Run `docker compose up -d`, inspect `docker compose ps`, logs, and `/api/health`.
4. Log in, create a `Grafana Local Lab` dashboard, and save it. If Prometheus is available, add a Time series panel using `up` or a verified metric; otherwise, save an empty dashboard with a description to prove persistence while documenting the missing-source limitation.
5. Run `docker compose down` then `docker compose up -d`; reopen the dashboard to verify the named volume.
6. Run `docker compose images`; if using a tag, inspect the pulled `RepoDigests` and record the full reference. If no digest is available, explain why and how to look it up in the relevant registry.
7. If Prometheus/Loki/Tempo are also present, configure and verify each data source in Explore; document the container addresses used to connect. Do not use `localhost` to reach another service on the network.
8. Describe how to update a tag/digest with a backup and explain why `down -v` must not be used during the persistence test.

### Evidence to Submit

| Evidence | Pass Criterion |
|---|---|
| Compose config (secrets redacted) | Pinned `image`; loopback port; named volume |
| Screenshot/output of `docker compose ps` and health check | Grafana is running and reachable |
| Image tag and digest (if available) | Distinguishes version label from downloaded artifact |
| Dashboard before and after container recreation | Dashboard remains intact after `down`/`up -d` |
| Data source test results (if present) | Query returns data or provides a specific diagnosis when source is absent |
| Upgrade/rollback description | Includes backup step and notes schema change risk |

### Self-Check Questions

1. Why is `grafana/grafana:latest` unsuitable when comparing lab results across multiple weeks?
2. After `docker compose down`, what preserves saved dashboards? Under what circumstances is data still lost?
3. Why does `http://localhost:9090` inside the Grafana container fail to reach Prometheus in another container?
4. What does pinning by digest guarantee that a release tag alone does not strictly guarantee?
5. Why does a single successful UI login not prove "Grafana is ready for logs/traces analysis"?

## 12. Practice Environment Completion Criteria

A local Grafana environment is considered **ready for subsequent lessons** when learners have verified: (1) Docker/Compose runs stably; (2) Grafana is accessible via localhost using a pinned tag/digest; (3) dashboards survive container recreation via a volume; (4) logs, health, and the actual running version can be inspected; (5) data sources are declared and query-tested when lessons require metrics, logs, and traces; (6) a manifest of versions, configurations, and pre-upgrade backup rules is documented.

From this foundation, learners can proceed to configure Prometheus/Loki/Tempo, build queries in Explore, create panels and variables, correlate metrics–logs–traces, and practice Grafana permissions and provisioning on the same reproducible environment.
