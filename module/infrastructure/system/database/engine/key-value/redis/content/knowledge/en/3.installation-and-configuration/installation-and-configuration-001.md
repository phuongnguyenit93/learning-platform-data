# Choosing the Redis Version, Distribution, and Licensing Terms

## 1. Why Must You Decide Before Installing?

In a system that uses Redis as a cache, session store, counter, queue, Redis Streams, or a real-time query data store, choosing the right software directly affects the **command set**, **upgradeability**, **operations**, **cost**, and **licensing obligations**. Although all are called "Redis", installation packages or services can differ in server version, built-in features, usage rights, and support services.

For example, a Java application that only uses `GET`, `SET`, `EXPIRE`, and `INCR` can run across many compatible server generations. However, an application using JSON, full-text search, vector search, or time series must check **which commands are actually available in the distribution**. A service that provides Redis to customers also needs to evaluate licensing terms more carefully than an application that only connects to an internal Redis instance.

This lesson belongs to the **Installation and Configuration** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, laying the foundation for subsequent topics: key and TTL design, persistence, caching, replication, clustering, Java clients, and performance diagnostics.

After this lesson, you will be able to:

1. Distinguish between **Redis version**, **distribution**, **deployment model**, and **usage license**.
2. Select a release branch based on support lifecycle, compatibility, and feature requirements.
3. Identify licensing changes across Redis 7.2, 7.4, and from Redis 8 onward.
4. Recommend installation channels for Linux, macOS, Windows, Docker, and managed services.
5. Create an auditable selection record before introducing Redis into a Java system.

## 2. Four Questions That Must Be Separated

Do not lump all decisions into the single question "which Redis version should we use?":

| Question | Example Answers | What to Verify |
|---|---|---|
| **Which software/product?** | Redis Open Source, Redis Cloud, Redis Software, a fork such as Valkey | Publisher, feature scope, operational responsibility |
| **Which version?** | A stable release in the 8.x branch, or an older branch still under support | GA release, patches, EOL, compatibility, and behavioral changes |
| **How to obtain the software?** | Docker image, APT/RPM repository, Homebrew, build from source, cloud service | Trusted source, CPU/OS, update and configuration strategy |
| **Under what terms is it used?** | BSD-3-Clause, an option in the Redis 8+ tri-license, commercial contract | The exact license attached to the artifact, how it is used/distributed/provided as a service |

A Docker image **does not automatically create a different license**. Likewise, sharing the RESP protocol does not mean two products always share the same features, support commitments, or usage rights.

## 3. Distinguishing Distributions and Products

### 3.1. Redis Open Source / Redis Community Edition

This is the line of Redis servers released by Redis Ltd. for users to self-install and operate. Naming and licensing have changed historically:

- **Redis 7.2 and earlier:** corresponding Redis releases were distributed under the BSD-3-Clause license.
- **Redis Community Edition 7.4 (and releases in the 7.4–7.8 period):** used a choice of RSALv2 or SSPLv1; these are *source-available* licenses and are not recognized by the Open Source Initiative (OSI) as open-source licenses.
- **Redis Open Source from Redis 8 onward:** released under a choice of one of **RSALv2, SSPLv1, or AGPLv3**. Among these three options, AGPLv3 is an OSI-approved open-source license.

Redis 8 integrates capabilities previously commonly accessed via Redis Stack, such as Redis Search, JSON, time series, and probabilistic data structures. Even so, **do not assume a command is always available solely from the "Redis 8" label**: you must verify the exact artifact, packaging/startup method, feature loading configuration, and limits of the managed environment.

### 3.2. Redis Stack

Redis Stack is the name of a distribution that bundles Redis with components such as JSON, Search, and several advanced data processing capabilities. It is important when reading documentation, images, or projects that use older-generation Redis Stack.

For **new deployments**, compare the built-in capabilities of Redis 8+ directly against your requirements instead of defaulting to Redis Stack to use JSON or Search. An older Stack image may use a different server, modules, and licensing terms than a Redis Open Source 8 image. When maintaining an existing system, check the version of **each component** and the corresponding migration guide.

### 3.3. Redis Cloud and Redis Software

| Product | Characteristics | Suitable When |
|---|---|---|
| **Redis Open Source** | Self-installed; self-managed patches, backups, HA/Cluster, security, monitoring | Controlling your own infrastructure; operational capability available; needs match the feature set |
| **Redis Cloud** | Managed Redis service; the provider manages many infrastructure and operational tasks according to the service tier | Wanting to reduce self-operation effort, needing contractual SLA/managed service |
| **Redis Software** | Commercial software for self-management in a private datacenter or cloud, with advanced operational capabilities | Needing a self-deployed enterprise product, commercial support, and included features |

Redis Cloud and Redis Software are **commercial products** with separate terms of service/contracts. "Redis Open Source can be used for free" does not imply that commercial services have the same limits, pricing, configurations, or support responsibilities. A managed Redis service from another cloud provider must also be evaluated **by its specific product name, engine version, and contract**.

### 3.4. Forks and Redis-Compatible Alternatives

**Valkey** is a separate project originating from the Redis 7.2.4 codebase and uses BSD-3-Clause. Some commands and clients may be compatible, but Valkey **is not** a "Redis 8 version" or a license choice for Redis 8 code. Each fork has its own release schedule, features, support conditions, and compatibility policies.

If an organization's requirements prioritize the BSD-3-Clause license or a service offering a Redis-compatible engine, compare options with real tests for the commands used, Lua/Functions, ACLs, replication, cluster, modules, data formats, and clients. You must not infer that "being able to connect with `redis-cli`" means full equivalence.

## 4. How to Choose a Redis Version?

### 4.1. Understanding Version Numbers and Release Types

Redis uses a **MAJOR.MINOR.PATCH** versioning structure:

- **Major** (e.g., 7 → 8): may introduce major changes in features, configuration, packaging, or compatibility.
- **Minor** (e.g., 8.2 → 8.4): releases features/improvements within a major line; release notes should be reviewed.
- **Patch** (e.g., 8.2.1 → 8.2.2): usually aimed at bug fixes and security patches. Do not skip new patches just because major/minor remain unchanged.

You must also distinguish:

| Release Type | Meaning | Recommendation |
|---|---|---|
| **GA/stable** | Official release for end users | Starting point when choosing for production |
| **RC / beta / preview** | Pre-release testing build before official release | Use in test environments to evaluate features |
| **Unstable / development** | Code under active development; interfaces or behavior may change | Do not use as the default for production systems |
| **Maintenance patches** | Bug/security fixes for a supported branch | Update according to testing and deployment policies |

The official version management page distinguishes between **standard releases** and **extended releases** with different maintenance windows; for example, Redis 8.2 is listed as an extended release. **EOL dates can change and depend on the branch**, so always cross-check the current support table before locking a version. An older release with a convenient license may not meet security and lifecycle requirements.

> **Version selection principle:** use a GA release that is still maintained, preferring the latest appropriate patch of a branch approved by the organization; evaluate major/minor changes via release notes; plan upgrades before EOL. Do not use the `latest` tag as an "approved version" for production.

### 4.2. Version Selection Matrix by Requirement

| Requirement | Version Criteria | Practical Notes |
|---|---|---|
| Basic String, Hash, Set, Sorted Set, TTL, Lists | Many branches qualify | Choose a maintained branch rather than looking only at the command set |
| Streams, consumer groups | Requires corresponding Streams commands | Check commands and API changes per release |
| Per-user ACLs | Requires a branch supporting ACLs and appropriate configuration | Java clients need user/password support or TLS if enabled |
| JSON, Search, time series, probabilistic data | Check Redis 8+ or an appropriate module/distribution bundle | Must confirm commands are available on the actual server |
| Replication, Sentinel, Cluster | Choose a version and configuration compatible with the architecture | Test failover, backup, and rolling upgrade procedures |
| Many existing Java services | Check Lettuce/Jedis/Spring Data Redis versions | Drivers use RESP2/RESP3, TLS, ACLs, and Cluster depending on configuration |
| Long-term new deployments | Review support lifecycle, features, license, and upgrade path | Avoid starting on a branch near EOL without reason |

You cannot decide based on "Redis runs in RAM so any version is fast." Performance depends on data, command patterns, I/O, CPU, latency, persistence, eviction, topology, and how the client is used.

### 4.3. Compatibility Verification Process

1. **List the commands actually used:** e.g., `GET`, `SET NX EX`, `XADD`, `XREADGROUP`, `EVAL`, `JSON.SET`; mark advanced commands and required modules.
2. **Check the release:** release notes, breaking changes, support policy, and server versions supported by the client.
3. **Run tests against the exact server type:** self-managed Redis, Redis Cloud, another managed service, or a fork; do not rely solely on a local environment.
4. **Test operational behavior:** ACL/TLS, reconnection, timeouts, pooling, backpressure, replication/failover, eviction, RDB/AOF, backup, and restore.
5. **Document the support scope:** server version, Java client version, image digest/package revision, CPU architecture, OS, and planned upgrade date.

## 5. Usage Terms and Licensing

License changes across Redis lines are a factor that must be considered right at the version selection step. The table below applies to **Redis lines released by Redis Ltd.** and does not automatically apply to forks, third-party distros, or cloud services.

| Redis Line | Typical License Options | What to Note |
|---|---|---|
| **Redis 7.2 and earlier** | BSD-3-Clause | Permissive license; still must retain copyright/terms notices per the license |
| **Redis Community Edition 7.4–7.8** | RSALv2 **or** SSPLv1 | Source-available, not an OSI-approved license; carries specific restrictions |
| **Redis Open Source 8+** | RSALv2 **or** SSPLv1 **or** AGPLv3 | Includes the OSI-approved AGPLv3 option; having three options does not mean obligations can be ignored |
| **Redis Cloud / Redis Software** | Terms of service or commercial license | Check usage rights, pricing, support, data, SLA, and related addenda |
| **Valkey** | BSD-3-Clause per the Valkey project | A different product from Redis; must verify compatibility and artifact |

Key characteristics of each license:

- **BSD-3-Clause:** allows many forms of use, modification, and distribution, subject to conditions regarding copyright/license notices and not using the author's name for prohibited endorsement.
- **RSALv2:** allows use, modification, and distribution under its terms, but places notable restrictions on **commercializing the software or providing it as a managed service** as specifically described in the license; requires retaining notices.
- **SSPLv1:** carries expanded source-code sharing obligations when offering the software as a service to others under the conditions specified in its terms. You must read the exact SSPL text when deploying a managed database model.
- **AGPLv3:** a copyleft license recognized as open source. It has obligations related to distribution, derivative works, and users interacting over a network with a **modified version** under the conditions of the AGPL. You should not interpret this to mean that every standalone Java application merely connecting to Redis over the network must automatically open-source its code; conclusions depend on the specific architecture and usage.

**Distinguish three scenarios:**

1. **An internal application connecting to an unmodified Redis server:** record the artifact, chosen license, and operational setup; do not extrapolate obligations as if building a managed Redis service.
2. **Packaging, modifying, or distributing Redis to customers:** examine obligations under the exact chosen license, modified source code, notices, delivery method, and combined components.
3. **Selling a managed Redis service to third parties:** carefully evaluate RSALv2 restrictions, SSPLv1/AGPLv3 terms, or suitable commercial contract options.

This is technical knowledge to inform decisions and ask the right questions; concluding legal obligations for a specific product must be based on **the license text accompanying the exact release** and the organization's legal department.

### 5.1. Usage Rights Review Checklist

| Question to Answer | Example Evidence Stored in the Selection Record |
|---|---|
| Which product and release are being used? | `redis-server --version`, artifact URL, image digest or package revision |
| Under which license is the artifact distributed? | `LICENSE` included with the release, official license page by version |
| Is Redis itself modified or its source integrated into another product? | List of patches, modules, build options |
| Run internally, distribute software, or provide Redis as a service to customers? | System diagram, product description, and contract |
| Are separate Redis Stack/modules/clients/GUIs used? | Component list, versions, and **separate** licenses |
| Is a managed service used? | Terms of service, support tier, SLA, data location |
| Who approves before going to production? | Product owner, operations, security, and legal if needed |

Do not conflate **Redis server**, **Jedis/Lettuce** libraries, the **Redis Insight** GUI, and third-party images or modules: these components can be licensed and released independently.

## 6. Choosing an Installation Channel

### 6.1. Docker/OCI Images

**Advantages:** fast setup for learning and test environments, consistency between developer machines and CI, easy packaging alongside Java services. Suitable when an enterprise has a container image control pipeline.

**Points to check:** image source (e.g., official Redis image), tag, digest, `amd64`/`arm64` architecture, Redis configuration, persistent volumes, container user, port mapping, update policy, and vulnerability scanning.

Learning example with a Redis 8.2 branch; before running, verify that the corresponding tag is still provided:

```bash
docker pull redis:8.2
docker run --rm --name redis-lab -p 127.0.0.1:6379:6379 redis:8.2
```

In another terminal:

```bash
docker exec redis-lab redis-cli PING
docker exec redis-lab redis-cli INFO server
docker exec redis-lab redis-server --version
```

The expected result of `PING` is `PONG`. The example restricts the port to loopback for experimenting on a personal machine. A container using `--rm` **without a volume** is only for hands-on practice; data is not guaranteed to persist after the container is removed. Redis exposing a port on an untrusted network must be protected with appropriate network configuration, ACL/authentication, and TLS; do not copy demo commands verbatim into production.

**Version pinning strategy:** `redis:8.2` is a branch-level tag and may change when patches are released; `redis:<MAJOR.MINOR.PATCH>` specifies the desired patch; **digest** is the exact way to identify an immutable artifact at pull time. For production, record the digest, image source, and testing procedure before updating; do not automatically pull `redis:latest` without evaluating changes.

### 6.2. Linux Package Repositories

On Ubuntu/Debian or RPM families, you can install from the **official Redis repository** or the Linux distribution's repository. The two sources may provide **different versions**, patch frequencies, package names, systemd units, and configuration layouts.

| Source | Benefits | Points to Check |
|---|---|---|
| Official Redis repository | Access to vendor-provided releases | GPG keys, official URLs, supported OS versions, upgrade procedure |
| OS repository | Integration with the distro's package manager | Versions may be older; distros may backport security patches without bumping major version |
| Build from source | Control over build flags and environment | Compiler/dependencies, reproducibility, maintenance, license, vulnerability updates |

Do not assume security status solely from `redis-server --version`: OS packages may include backported patches. Check both security advisories and the vendor's package revision.

### 6.3. macOS and Windows

- **macOS:** Homebrew or Docker is suitable for learning; verify the package version and compatibility with Apple Silicon/Intel architecture.
- **Windows:** Docker Desktop with Linux containers or WSL2 running the Linux version of Redis are common development setups. Memurai is a Redis partner providing a solution to run Redis on Windows; check the specific edition, version, license, and compatibility level.
- **Do not use discontinued Windows Redis packages from unknown sources** as a production standard just because installing via an `.exe` file is convenient.

A Windows environment running Docker or WSL2 does not necessarily share the same service startup mechanism, file paths, and resource limits as a production Linux VM. Test on the target environment type before migrating configurations.

### 6.4. Managed Services

With Redis Cloud or other managed cache services, you typically **do not choose the Redis image and config file directly**. Instead, verify:

- Supported engines, available versions, maintenance schedules, and auto-upgrade policies.
- Command set, RESP2/RESP3, Lua/Functions, modules, ACLs, TLS, endpoints, private networking.
- Topology, failover, backup/restore, retention, replication, data regions, and scaling capabilities.
- RAM limits, throughput, connections, key/response sizes; pricing, quotas, and support responsibilities.

A managed service compatible with the Redis protocol **does not automatically** support every command, `CONFIG`, `MODULE LOAD`, or Cluster mode that self-installed Redis supports.

## 7. Technical Conditions of the Runtime Environment

Choosing the right version/distribution is only the first step. Before finalizing, confirm the conditions that could alter the architecture:

| Condition Group | What to Answer | Consequence if Ignored |
|---|---|---|
| **CPU/OS** | Are the Linux distro and CPU architecture supported? | No matching binary or unexpected performance |
| **RAM** | What are the working set, memory fragmentation/bloat, client buffers, fork/COW, and `maxmemory` limits? | OOM, eviction, write errors, or outages |
| **Data** | Is Redis a rebuildable cache or a data store that must be retained? | Wrong choice of AOF/RDB, backups, and RPO/RTO |
| **Topology** | Single instance, primary/replica + Sentinel, or Redis Cluster? | Wrong assumptions about HA and multi-key atomicity |
| **Security** | Network isolation, ACLs, TLS, secrets, audit? | Data exposure or unauthorized operations |
| **Compatibility** | Java client, RESP, new commands, modules, and retry behavior? | Runtime errors despite successful initial connection |
| **Monitoring** | Latency, CPU, memory, hit ratio, evictions, replication lag, persistence health? | Failure to detect performance degradation or data loss |
| **Operations** | Patching, rollback, backup, recovery, incident response procedures? | No safe way to upgrade or recover |

For Java, pay particular attention to how the client handles **timeouts, automatic reconnection, pooling, command retries, TLS, authentication, and Cluster redirections**. A successful `PING` connection is only a minimum requirement; it does not prove the application works properly during failover or high load.

## 8. Four Typical Selection Scenarios

### Scenario A — Learning Redis and Doing Java Exercises

**Context:** need String, Hash, Set, Sorted Set, Streams, TTL, transactions, replication, and observability commands. Docker is available on a laptop, and long-term data retention is not needed yet.

**Reasonable choice:** a GA Redis Open Source image from a supported branch, such as the 8.2 branch for illustration, running bound to port `127.0.0.1`. Record the image tag/digest for a reproducible learning environment. To try new features, verify that the commands are properly packaged/initialized in the image.

**Conditions:** laptop RAM/CPU, Docker permissions, free port, image source, and never sending real passwords or real data into the lab environment. You can omit a volume in short demos, but you need to add a volume and backup plan in persistence lessons.

### Scenario B — Spring Boot Using Redis as a Cache in Production

**Context:** multiple Java instances needing `GET`/`SET`/`EXPIRE`, TTL, low latency, monitoring, failover, and security patches. No special modules required.

**Reasonable choice:** a supported stable branch offering all primitives, tested with Lettuce/Jedis/Spring Data Redis; choose **self-managed Redis Open Source** if you have an operations team or a **managed service** if you want to offload infrastructure duties. The specific version must be based on lifecycle and test results.

**Conditions:** private network, appropriate ACL/TLS, memory limits/eviction, measuring cache hits and latency, failover/retry, backup policy depending on the cache's role, and an upgrade plan. The license must match the actual running version.

### Scenario C — Application Needing Redis JSON and Search

**Context:** the application needs `JSON.SET`, full-text or vector search, has indexing requirements, and needs greater CPU/RAM resources than a simple cache.

**Reasonable choice:** evaluate Redis 8+ with built-in features, or a managed service supporting the exact required command set. For legacy Redis Stack systems, review migration paths and module versions.

**Conditions:** confirm `COMMAND INFO JSON.SET` and corresponding commands return valid results in the real environment; check client compatibility, index policies, persistence/backups, memory limits, and module access permissions.

### Scenario D — Company Offering Redis as a Service to Customers

**Context:** a product selling multi-tenant Redis endpoints/managed services to third parties.

**Reasonable choice:** elevate license terms and contracts to architectural criteria from the outset. Cross-check RSALv2, SSPLv1, AGPLv3, or a commercial Redis agreement; consider another product/fork if different licensing is required.

**Conditions:** legal must confirm the service delivery model, distribution of modified versions, source-code disclosure obligations, and accompanying terms. Decisions cannot be made solely on benchmarks or Redis features.

## 9. Practice: Confirming the Exact Version, Features, and Deployment Scope

After spinning up Redis in a test environment, run the **read-only informational** commands below using `redis-cli` or inside the container:

```bash
redis-cli PING
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO replication
redis-cli COMMAND INFO XREADGROUP
redis-cli COMMAND INFO JSON.SET
redis-cli MODULE LIST
```

**How to read the results:**

- `PING` returning `PONG` proves connectivity works; it does **not** prove the configuration is secure.
- `INFO server` contains `redis_version` and runtime environment details. Compare against the approved version.
- `INFO persistence` and `INFO replication` help observe the persistence mechanism and topology role.
- `COMMAND INFO <name>` shows whether a command is supported by the server; `JSON.SET` may be unavailable if the JSON component is not loaded in the current packaging.
- `MODULE LIST` provides module info on systems that allow executing the command; in some managed services query permissions may be restricted, and built-in features may not be presented like standalone modules.

Before release, add tests executing commands from the **Java application itself**, including TLS and ACL connections, multi-key operations, stream consumers, timeouts, reconnects, and error scenarios. Do not test heavy load-generating commands or configuration changes on systems actively serving customers.

### 9.1. Sample Decision Record

Each project should keep a short record, for example:

```yaml
service: java-order-service
use_cases:
  - cache-with-ttl
  - streams-consumer-group
product: Redis Open Source
deployment: self-managed-container
server_version: "<chosen-GA-version>"
artifact: "<image-registry>/<image>:<tag>"
image_digest: "<actual-sha256>"
license_option: "<chosen-license-for-version>"
java_client: "<lettuce-or-jedis-and-version>"
compatibility_test: "<test-results-link>"
support_eol_checked_on: "<check-date>"
upgrade_owner: "<responsible-team>"
rollback_plan: "<runbook-link>"
```

Strings in angle brackets (`<...>`) are **placeholders** and must be replaced with actual evidence; this is an illustrative template, not a Redis configuration that can be loaded directly.

## 10. Common Mistakes

1. **Choosing `latest` and treating it as a pinned version.** Dynamic tags can change when CI or servers re-pull the image. Pin the version, store the digest, and test patches periodically.
2. **Assuming all Redis versions use a BSD license.** Policy changed in Redis 7.4 and 8; check the exact terms by branch.
3. **Calling RSALv2 or SSPLv1 OSI-approved open-source licenses.** These two licenses belong to the source-available group; Redis 8 adds the AGPLv3 option.
4. **Assuming all Redis Stack features appear automatically in every image and managed service.** You must verify the version, loaded components, and available command set.
5. **Believing "Redis-compatible" means having the same Cluster mode, persistence, and modules.** You need to test the exact behavior you rely on.
6. **Installing an old version just because a demo guide worked.** Check security patches, EOL, OS, and client compatibility.
7. **Exposing Redis to the Internet after running a Docker demo.** Restrict networking, enable appropriate authentication/protection methods, and separate dev and production environments.
8. **Confusing the Redis server license with licenses of GUIs, Java libraries, or cloud services.** Check each artifact and contract separately.

## 11. Review Questions and Applied Exercise

**Questions:**

1. How are "Redis 8.2", "Redis Docker image", and "Redis Cloud" three distinct concepts?
2. Why does an image tagged `redis:latest` fail to meet production environment reproducibility requirements?
3. How do Redis 7.2, Redis 7.4, and Redis 8+ differ in license options?
4. What does an application using `XREADGROUP` and `JSON.SET` need to verify beyond a successful Redis connection?
5. When comparing self-managed vs. managed services, which responsibilities should be explicitly documented for backups, failover, and upgrades?
6. Why is RESP compatibility insufficient to guarantee a Java application behaves identically on Redis and a fork?

**Exercise:** Your team is developing a Java shopping cart application with TTL caching and Streams. Draft **two proposals**: Redis Open Source on Docker/Kubernetes and a managed Redis service. Each proposal must include stable/patch version, artifact source or engine info, support status, license/contract, command coverage, security measures, persistence/backup strategy, operational cost, and upgrade plan. Choose an option only after both have verifiable evidence.

## 12. Official Reference Documentation

The links below should be re-checked at the time of selection, as release tables, support levels, and terms of service may be updated:

- [Redis — Licenses](https://redis.io/legal/licenses/): license matrix by version and component.
- [Redis Open Source — Version management](https://redis.io/docs/latest/operate/oss_and_stack/install/version-mgmt/): versioning scheme, standard/extended releases, and EOL.
- [Redis — Install Redis Open Source](https://redis.io/docs/latest/install/): supported platforms and installation methods.
- [Redis — Downloads](https://redis.io/downloads/): starting point for finding official versions and artifacts.
- [Redis — Redis Open Source 8.0 release notes](https://redis.io/docs/latest/operate/oss_and_stack/stack-with-enterprise/release-notes/redisce/redisos-8.0-release-notes/): feature and license changes when upgrading to Redis 8.
- [Redis — Redis products](https://redis.io/docs/latest/operate/): comparison of Redis Open Source, Redis Cloud, and Redis Software.
- [Valkey project](https://valkey.io/): review Valkey's license, lifecycle, and compatibility documentation.

**Final principle:** choose the version based on **features + compatibility + support lifecycle**, choose the distribution based on **environment and operational responsibility**, and confirm usage terms based on **the specific artifact's license**. Save your evidence so future upgrades, audits, and incident troubleshooting have a clear basis.
