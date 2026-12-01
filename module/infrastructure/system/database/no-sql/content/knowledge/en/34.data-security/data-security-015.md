# Patching Drivers/Servers and Evaluating the Impact of Extension Features

A Java application may keep reading and writing to MongoDB, Cassandra, Redis, or DynamoDB without trouble even when its driver, server, plugins, or connectors are outdated. The concern is not merely performance: a vulnerability in a driver, transitive library, authentication mechanism, server component, or extension feature can open a new attack path. Conversely, patching a component without testing compatibility can break API connectivity, duplicate transactions, strip cluster quorum, stop CDC from resuming at its checkpoint, or render backups unreadable by new replicas.

This lesson **NoSQL Database → Data Security → Patching Drivers/Servers and Evaluating the Impact of Extension Features** covers how to manage two parallel risks:

1. **Unpatched risk:** running components harbor known security flaws, missing fixes, or end-of-support status.
2. **Change risk:** patches, upgrades, or extensions alter protocols, permissions, data formats, topology, operations, or application behavior.

The goal is neither “always upgrade everything to the bleeding edge at all costs” nor “never touch a running system.” The goal is to **know exactly which components execute in production, prioritize vulnerabilities in context, deploy fixes safely, and enable extensions only after understanding their privileges, resource consumption, and failure modes**.

Running scenario:

```text
Application:
    Java order-service
      ├── NoSQL Java driver + transitive dependencies
      ├── connection pool, TLS, authentication
      └── CDC projection worker

Infrastructure:
    NoSQL primary/replicas or managed service
      ├── storage/replication/protocol
      ├── authorization and audit settings
      └── optional extensions / modules / scripts

Changes to evaluate:
    - Driver has a security advisory.
    - Server requires a security patch.
    - Team wants to enable a plugin/UDF/module to reduce latency.
```

> Never apply one universal upgrade recipe across all NoSQL engines. Rolling-upgrade capabilities, version compatibility, feature-flag scopes, extension code-execution rights, and downgrade feasibility depend on product, version, deployment mode, and provider. Configuration and command snippets in this lesson are illustrative examples that require adaptation—**never copy them blindly onto production**. Never guess CVEs, affected versions, or fixes without consulting official advisories.

---

## 1. Terminology: patching, upgrading, hardening, and extending

| Term | Core meaning | Example |
| --- | --- | --- |
| **Security patch** | Fixes a specific identified vulnerability | Release patching validation or authentication |
| **Maintenance release** | Bug fixes and minor improvements | Driver or server maintenance patch |
| **Minor/major upgrade** | Advances version and may alter behavior or APIs | New driver or server generation |
| **Configuration hardening** | Shrinks attack surface via configuration | Enforce TLS, disable unused features, restrict roles |
| **Extension/plugin/module** | Code or add-on extending engine, driver, or pipeline capabilities | Redis module, search plugin, CDC converter |
| **Feature enablement** | Turning on a capability already shipped in the product | Server-side scripting, change streams, UDFs |
| **Protocol change** | Alters how client and server communicate | Driver handshake / wire protocol |
| **Data format migration** | Alters how data, indexes, or logs are stored or parsed | Storage format / feature-compatibility transition |

One change often spans multiple rows. For instance, a major-version security upgrade may simultaneously alter storage formats and authentication defaults. Classify changes by **actual impact**, never by release label alone.

## 2. Distinguishing “updated the package” from “eliminated the risk”

Common pitfalls:

```text
Build file declares the new driver version
    yet production pods still run the old image.

Server image pulled the new tag
    yet the running process never restarted or rolled out.

Dependency manifest updated
    yet a shaded fat JAR still bundles the vulnerable JAR.

Cluster has patched nodes
    while unpatched nodes still serve traffic.

Managed service received provider infrastructure patches
    while client SDKs, credentials, and feature configs stayed untouched.

Extension is disabled in config
    yet the binary/script and dynamic loading privileges remain.
```

**Verify the exact versions and configs running on every live execution path**, not merely Git commits or desired-state manifests.

## 3. Three layers requiring separate patching discipline

Diagram:

```mermaid
flowchart TD
    APP[Java application image] --> DRV[Driver / SDK / dependencies]
    DRV --> TLS[Transport: TLS, auth, protocol]
    TLS --> DB[NoSQL server or managed service]
    DB --> EXT[Server extensions / scripts / modules]
    DB --> CDC[CDC / backup / admin connectors]
    CDC --> TARGET[Broker / projection / other stores]
```

Layers:

- **Client/application layer:** Java driver, transitive dependencies, TLS provider, serializers, connection pool, instrumentation, JVM, and container base image.
- **Database/server layer:** server binary/container/managed engine, OS libraries, replication, auth, storage, configs, and network endpoints.
- **Extension/integration layer:** modules/plugins/UDFs/scripts, custom authenticators, CDC connectors, backup agents, search extensions, converters, and operator tooling.

An advisory or fix in one layer never automatically secures the others. Likewise, upgrading the server does not upgrade drivers inside application pods.

## 4. Threat modeling before selecting a patch

Ask:

1. Can an attacker reach the endpoint from the Internet or only the internal network?
2. Is authentication required prior to exploitation?
3. What read, write, and admin scope does the service account hold?
4. Does input originate from end users, event streams, backups, or operators?
5. Does the flaw impact availability, confidentiality, integrity, or all three?
6. Could it lead to remote code execution, sensitive data disclosure, privilege escalation, denial of service, or data corruption?
7. Does any extension execute code directly inside the NoSQL server process?
8. Does the store hold PII, secrets, payment records, or sensitive tenant data?
9. Could compromising one node pivot to replicas, the admin control plane, or downstream sinks?
10. Do existing defenses actually block the exploitation path?

Never prioritize solely by product name and published severity. **Exploitability in your concrete environment** drives triage, yet never dismiss a flaw merely because an endpoint “sits in a private network.”

## 5. Building an inventory: you cannot patch what you cannot see

A **software and component inventory** must track both dependencies and where they execute.

| Component | Example fields to record | Why it matters |
| --- | --- | --- |
| Java runtime | JDK vendor/version, base image digest | TLS providers and runtime security |
| NoSQL driver | Artifact/module/version | API, wire protocol, and security fixes |
| Transitive library | Serializer, Netty, HTTP/TLS client | Indirect vulnerabilities |
| NoSQL server | Engine, edition, build, version | Server patches and support status |
| Cluster node | Host, region, role, version | Mixed-version state and blast radius |
| Managed service | Engine compatibility mode, provider maintenance | Division of patching duties |
| Extension | Name, version, hash/signature | Code executing inside or beside the DB |
| Connector | CDC source/sink, SMT/transformer, version | Reads/writes sensitive data |
| Admin/backup tool | CLI, operator, exporter | Elevated privileges and export paths |
| Configuration | TLS/auth modes, script permissions, ACLs | Attack surface outside version numbers |
| Owner | Team, criticality tier, SLO | Incident accountability |

Maintain inventories via SBOMs, image metadata, IaC state, runtime diagnostics, and configuration management. **A build-time SBOM does not prove runtime pods use that image**, so reconcile against live deployments.

## 6. SBOMs and dependency graphs

A **Software Bill of Materials (SBOM)** lists components, versions, and dependency relationships, commonly formatted as CycloneDX or SPDX.

Conceptual dependency tree:

```text
order-service
  ├── nosql-driver
  │    ├── transport-library
  │    ├── codec-library
  │    └── logging-abstraction
  ├── metrics-agent
  └── CDC/serialization libraries
```

A vulnerability can reside inside `transport-library` even when the application never imports it directly.

Practices:

- Track both direct and transitive dependencies.
- Inspect the actual resolved versions on `runtimeClasspath`, not just requested versions.
- Check for multiple bundled copies of a library inside shaded/fat JARs.
- Tie SBOMs to immutable artifact digests and build IDs.
- Track the JDK and OS/container image layers beyond JARs.
- Inventory native libraries and dynamically loaded plugins outside Maven/Gradle.
- Record scanner version and vulnerability-feed timestamp.
- Document evidence for any false-positive or non-reachable assessments.
- Regenerate SBOMs on every image rebuild or deploy.

**Never treat a “clean dependency scan” as proof that server extensions or server configs are secure.**

## 7. Direct vs transitive dependencies

Suppose:

```text
order-service -> NoSQL driver A -> library B -> library C
```

An advisory affects `C`. Upgrading driver `A` may pull a patched `C`, yet not always because:

- Dependency constraints or lockfiles pin the older version.
- Another library on the runtime classpath forces an older version.
- A dependency is shaded into a fat JAR.
- Forcing a newer transitive version breaks API compatibility.
- The driver explicitly supports only a bounded transport-library range.

Workflow:

```text
Identify affected class/package and resolved artifact.
Determine whether vulnerable code path is reachable.
Find vendor-supported fixed combination.
Update dependency constraints cautiously.
Run compile, integration, compatibility and security tests.
Verify runtime artifact after deployment.
```

Never force a transitive dependency onto a new major version purely to silence a scanner without verifying driver compatibility.

## 8. Version axes you must manage together

Do not track only:

```text
Java driver version = X
Server version = Y
```

Track at minimum:

```text
JDK / JVM
    ↕
Driver API + dependency stack
    ↕
Authentication/TLS/protocol
    ↕
NoSQL engine server
    ↕
Storage/index/log format
    ↕
Extensions/plugins/connectors
```

A workload **compatibility matrix**:

| Axis | Question |
| --- | --- |
| JDK ↔ driver | Does the driver support the active JDK runtime? |
| Driver ↔ server | Are handshake, protocol, and features compatible? |
| Driver ↔ auth | Did SCRAM, IAM, OIDC, TLS, or certificate behavior change? |
| Driver ↔ app | Did method signatures, exceptions, or default retries change? |
| Server ↔ replica | Are mixed-version rolling nodes supported during the upgrade window? |
| Server ↔ storage | Are data-format or feature-compatibility transitions one-way? |
| Server ↔ extensions | Do module/plugin ABIs and APIs match? |
| CDC ↔ source | Can resume tokens, log formats, and checkpoints continue cleanly? |
| Backup ↔ restore | Do backups created by the new version restore onto intended targets? |

**A passing connection handshake does not prove transaction semantics, CDC continuity, or data integrity.**

## 9. Support lifecycles and EOL

A component can be:

```text
Running fine
    yet already past vendor end-of-support.
```

Risks:

- No official security patches will be released.
- Scanners struggle to suggest clean upgrade paths.
- Newer drivers may drop compatibility.
- Compliance policies may forbid unsupported software.
- Vendor support may refuse assistance during incidents.
- Third-party extension authors may have abandoned the project long ago.

Track:

- Current version and release channel.
- Vendor EOL / support status.
- Latest active security maintenance branch.
- Approved upgrade target.
- Target ETA and owner.
- Known incompatible extensions.
- Formal exceptions and compensating controls if upgrades must wait.

Never guess an EOL date from memory—confirm against current vendor announcements.

## 10. Vulnerability intelligence sources

When triaging a component, consult:

- Vendor security advisories and release notes.
- Official package/repository maintenance notices.
- CVE records and verified upstream references.
- Vulnerability databases specifying exact affected and fixed versions.
- Scanner outputs and SBOM matches.
- Verified exploitability intelligence when available.
- Incident reports matching your deployed versions.
- Internal component inventories and deployment topology.

A single CVE can map to different affected version ranges across distributions and forks. **Match against the specific vendor or managed provider's patch notes**, never naive version-string comparisons alone.

If an advisory requires authentication or an optional feature that is disabled, record concrete evidence. When facts are unclear, keep status as `UNDER_INVESTIGATION`—never prematurely mark `NOT_AFFECTED`.

## 11. CVSS severity is not your sole priority metric

A high-CVSS flaw may be lower urgency if:

- It resides in an API the service never invokes or exposes.
- It requires tightly restricted admin credentials.
- It affects only a disabled module.
- The vendor confirms an active mitigation blocks it.

Conversely, a medium/low-CVSS flaw can demand urgent action when:

- The endpoint is Internet-exposed.
- It creates a clear data-exfiltration path.
- The workload credential holds broad privileges.
- The component is a single point of failure.
- Active automated exploitation exists in the wild.
- It undermines tenant isolation or transaction integrity.

Combine factors:

```text
Severity + exploit maturity + exposure
+ reachable code path + privileges required
+ asset criticality + compensating controls
+ remediation risk + time to patch
```

Never cite “no public exploit seen yet” to postpone patching a dangerous reachable flaw indefinitely.

## 12. Classifying findings with evidence-backed states

Lifecycle model:

```text
NEW
    -> TRIAGED
    -> AFFECTED / NOT_AFFECTED / NEEDS_EVIDENCE
    -> FIX_AVAILABLE / MITIGATION_ONLY / NO_FIX_YET
    -> SCHEDULED / EMERGENCY
    -> DEPLOYED
    -> VERIFIED
    -> CLOSED
```

For `NOT_AFFECTED`, document either:

- The component is genuinely absent at runtime, or
- The vulnerable code path is provably unreachable, or
- The vendor confirms your exact edition/configuration is unaffected.

For `MITIGATION_ONLY`, document:

- The active compensating control.
- Verification level.
- Accountable owner.
- Next review date.
- Plan to migrate onto a fixed version.

Never dismiss a finding off dashboards merely to shrink alert counts.

## 13. Risk-based patching priority matrix

| Context | Priority action |
| --- | --- |
| Highly exploitable flaw on a reachable endpoint | Emergency patch or mitigation per incident policy |
| Privilege escalation in an admin-privileged plugin | Disable/restrict the feature and patch rapidly |
| Vulnerable driver where the service avoids the affected API | Verify, schedule, and patch within standard cycle |
| Unsupported / EOL server | Owned upgrade plan with deadline and compensating controls |
| Affects only an infrequently run migration tool | Restrict tool/credentials and patch before next run |
| No vendor fix available yet | Mitigate, isolate, monitor closely, watch advisories |
| Patch forces an irreversible storage migration | Run full rehearsals, verify recovery, roll out conservatively |
| Managed service handles server binary patches | Track provider advisories/maintenance and patch client/app layers you own |

Exact remediation SLAs belong to organizational policy and compliance mandates—never treat this table as a universal SLA standard.

## 14. Patch availability is not immediate compatibility

Vendor release of a fix does not guarantee all components can upgrade simultaneously.

For example:

```text
Fixed server requires protocol level P.
Old Java driver only supports previous protocol range.
A CDC connector does not understand new change token format.
A Redis module is compiled for old server ABI.
```

Select a **compatible combination** and follow a supported rollout order, such as:

```text
Upgrade client drivers to a version compatible with old and new server.
Verify application.
Roll server nodes following vendor-prescribed order.
Enable any new server feature only after cluster reaches target state.
Upgrade/remove extensions or connectors as required.
```

This is a conceptual sequence, **not an unconditional “always drivers before servers” rule**. Some engines/protocols mandate a different order—always follow the vendor's upgrade guide.

## 15. Distinguishing rolling upgrades from zero downtime

A rolling upgrade cycles instances or nodes sequentially. It **helps** limit disruption without guaranteeing zero downtime:

- Primary elections can time out or abort in-flight requests.
- Write quorum can dip below threshold briefly.
- Replica lag shifts read freshness.
- Authentication or config mismatches can appear across nodes.
- Connection pools can suffer reset and reconnect storms.
- Clients may misbehave across mixed server versions.
- CDC consumers can lag past resume windows.
- Disconnected writes can leave `UNKNOWN` outcomes.

Availability guarantees come from topology, client idempotency/retry design, and empirical measurement—never from the word “rolling.”

## 16. Preflight checklist before a server patch

Preparation checklist:

```text
[ ] Patch target confirmed from official vendor source.
[ ] Exact asset inventory verified by node and Region.
[ ] Driver/JDK/extension compatibility matrix checked.
[ ] Recent backup and verified restore drill completed.
[ ] Disk, CPU, and network headroom adequate for rolling/rebalance.
[ ] Replica health and lag within safe bounds.
[ ] Quorum and failure domains clearly mapped.
[ ] Change stream / CDC checkpoints captured cleanly.
[ ] Maintenance window, SLA expectations, and comms ready.
[ ] Near-production staging canary tested.
[ ] Feature-compatibility / data-format risks reviewed.
[ ] Clear rollback limits defined across config, binary, and data.
[ ] Stop conditions and authority to halt assigned.
[ ] Per-node and per-client auditing/monitoring active.
```

A backup sitting on disk that has never been test-restored **does not prove recoverability**.

## 17. Quorum and node replacement ordering

In replicated clusters, every step must account for **required replicas and fault domains**.

Conceptual example:

```text
Replicas: A, B, C
Required write quorum: 2

Take A offline for patch:
    B + C must remain healthy enough to serve.
```

Watch out for subtleties:

- Asymmetric node roles or primary/leader status.
- Taking a node down triggers heavy catch-up replication on return.
- B and C sharing the same availability zone.
- Different read consistency levels.
- Skewed shard or partition ownership.
- A “healthy” node still lacking spare disk or network headroom.

Never apply a blind “one node at a time” rule without checking vendor quorum and upgrade guidance.

## 18. Mixed-version windows are high-risk periods

During a rolling upgrade:

```text
Node A: new server version
Node B: old version
Node C: old version
```

Verify:

- Inter-node replication across mixed versions.
- Wire protocol compatibility.
- Leader election behavior.
- Data and index format compatibility.
- Feature flags remain off for capabilities older nodes reject.
- Node join/rejoin consistency.
- Uniform authentication and TLS enforcement.
- Plugin/module loading compatibility per server version.
- Accurate client topology routing.

**Mixed-version operation is usually supported only along specific upgrade paths for limited durations**, never as a permanent production topology.

## 19. Feature compatibility and downgrade limits

Some databases enforce versioned feature-compatibility levels or storage-format transitions. Once crossed:

```text
Binary upgrade completed
    -> new feature compatibility enabled
    -> metadata/storage changes may become irreversible
```

Never assume:

```text
Rollback = run old container image.
```

Real rollback may demand:

- Stepping down feature compatibility while still supported.
- Deferring new feature activation until the whole cluster stabilizes.
- Restoring backups onto a fresh cluster running the older version.
- Replaying logical writes from a valid recovery checkpoint.
- Cutting traffic over to an older environment via controlled migration.

Once on-disk formats diverge incompatibly, booting the old binary over upgraded storage **can fail or corrupt data**. Always confirm downgrade paths with vendor docs rather than guessing.

## 20. Rollback strategies across layers

| Change type | Possible rollback | Risks |
| --- | --- | --- |
| Java driver only | Revert application image | API/serialization behavior may already differ |
| Server binary maintenance | Follow vendor-supported reverse path | Storage and wire-protocol compatibility |
| TLS/auth config | Restore approved prior config | Reverts to weaker security posture |
| Index build | Controlled drop/disable of index | Rebuild/drop cost and query-plan shifts |
| New data format | Restore/migrate per vendor path | Not a simple in-place binary downgrade |
| Plugin/module enablement | Disable, unload, or roll back plugin | Plugin-owned state/data formats may persist |
| CDC connector | Restore safe config and checkpoint | Duplicate or missed events |
| Client feature flag | Turn off new code path | Records written under the new format may be unreadable |

**A valid rollback restores the full business contract**, not merely a process `UP` health check.

## 21. Backups are part of patch security

Before any change capable of affecting data:

- Confirm fresh backups and proper retention.
- Verify backup encryption and narrow access permissions.
- Record schema, index, and configuration versions.
- Confirm Point-In-Time Recovery capabilities where offered.
- Align RPO/RTO expectations with business owners.
- Test restoring into an isolated target environment.
- Validate data correctness, ACLs, and tenant isolation post-restore.
- Prevent maintenance scripts from pruning or overwriting pre-patch backups.
- Plan CDC/outbox replay across the gap between snapshot time and recovery point.

Even on managed services providing backup APIs, configuring policies, retention, and verifying restores remains your responsibility.

## 22. Security patches can alter authentication

After an upgrade:

```text
Old client TLS/auth method -> accepted.
New server stricter policy -> rejected.
```

Check:

- TLS versions and cipher-suite policies.
- Certificate chains and trust anchors.
- Hostname verification.
- mTLS client certificates.
- IAM, OIDC, and token-refresh flows.
- SCRAM or native authentication mechanisms.
- Authentication database or realm.
- Default role grants and authorization behaviors.
- Certificate revocation and rotation handling.
- Connection-string parsing and URI encoding rules.

Never work around stricter policies by disabling TLS verification or flipping on insecure compatibility flags permanently. If a brief transition mode is unavoidable, bound scope and lifetime strictly with a removal plan.

## 23. “TLS enabled” differs from “TLS verified properly”

A Java client can open an encrypted socket yet remain insecurely configured:

```text
TLS enabled: yes
Hostname verification: disabled
Trust store: accepts arbitrary certificate
```

That provides zero assurance of server identity.

During driver/server upgrades:

- Keep hostname verification active.
- Use policy-approved CA/trust bundles.
- Never embed private keys in source repositories.
- Test certificate expiration and rotation paths.
- Run a negative test confirming wrong-certificate hosts fail handshake.
- Verify clients cannot silently downgrade to plaintext.
- Monitor TLS handshake failures and negotiated protocols.
- Keep `trustAll` staging workarounds out of production configs.

**Patching must never weaken transport authentication.**

## 24. Java driver upgrades: test far beyond compilation

A driver can compile cleanly yet alter:

- Connection pooling and topology discovery.
- Retry defaults and retryable reads/writes.
- Operation timeouts and deadlines.
- Codecs, serialization, `null` handling, and numeric mappings.
- Exception classes and error labels.
- Authentication negotiation.
- TLS provider behavior.
- Default read/write consistency levels.
- Multi-document transaction and session semantics.
- Monitoring, metrics, and tracing hooks.
- Cursor and pagination mechanics.
- Backpressure and reactive/async execution.
- Bundled native dependencies.
- Deprecated or removed APIs.

**Successful compilation never proves query correctness or write semantics**, especially where changed retry defaults after timeouts can double business side effects.

## 25. Drivers are not automated schema-migration tools

A new client library does not automatically:

```text
Convert all documents.
Rebuild indexes.
Update TTL semantics.
Migrate data partitions.
Change CDC checkpoints.
```

Separate workstreams cleanly:

```text
Driver/library update
Server/engine update
Schema/index changes
Data backfill
Feature activation
```

You can coordinate them under one release program while preserving independent gates, owners, and rollbacks for each stage.

Bundling all five changes into one rollout makes root-cause analysis nearly impossible when failures strike.

## 26. Pre-rollout driver test matrix

| Test | Purpose |
| --- | --- |
| Point reads | Key/value fidelity and field mapping |
| Indexed range/list queries | Unchanged filter, sort, and pagination |
| Conditional writes / CAS | Lost-update and conflict semantics |
| Transaction commits | Atomicity, retries, and unknown outcomes |
| Deletes / TTLs | No data resurrection; proper expiration |
| Read consistency | No silent weakening of freshness guarantees |
| Connection loss | Proper backoff and bounded retries |
| Server failover | Reconnection and topology discovery |
| TLS / cert rotation | Strict authentication and chain verification |
| Authorization denials | Never fall back silently to admin credentials |
| Serialization edge cases | Big integers, decimals, timestamps, nulls |
| CDC / change streams | Resume, deduplication, and ordering |
| High concurrency | Pool behavior and p95/p99 latency |
| Mixed versions | Old and new drivers coexisting safely |
| Extension-backed APIs | Script/UDF/module compatibility |
| Native/transitive deps | Exact resolved runtime classpath |

This is a **scope matrix**; concrete test cases must map to your application's actual call paths.

## 27. Server patches can shift performance

Even maintenance releases can:

- Adjust query optimizers and index selection.
- Change thread scheduling or I/O paths.
- Modify memory and caching heuristics.
- Alter compaction or GC characteristics.
- Tighten previously loose feature limits.
- Add validation or audit overhead.
- Change timeout enforcement.
- Strengthen security checks adding CPU per operation.

If API p99 climbs post-patch, compare apples-to-apples across:

```text
Same workload
Same data/tenant skew
Same index/schema
Same consistency/durability
Same cache state
Same topology and traffic mix
```

Never hastily revert a security patch over an uncontrolled benchmark comparison. Optimize queries or scale resources while keeping correctness and auth guarantees intact.

## 28. Canary rollouts for driver updates

Stepwise strategy:

```text
1. Build new app image with fixed driver.
2. Record image digest, SBOM, JDK/driver versions.
3. Run unit + integration/security regression.
4. Deploy to staging with representative NoSQL topology.
5. Run chaos/failover and retry tests.
6. Route small approved traffic cohort to canary.
7. Compare against stable pods under same SLO.
8. Expand cohort gradually if gates pass.
9. Keep ability to stop/revert app image.
10. Verify every production pod uses expected artifact.
```

Set stricter **rollback gates** for data corruption and authorization errors than for latency metrics. Great p99 latency never offsets a cross-tenant leak or double charge.

## 29. Comparing only versions during canary misses data bugs

Example:

```text
Old driver:
    serializes amountMinor as 64-bit integer.

New codec path:
    converts through double or wrong decimal mapping.
```

Latency looks unchanged while monetary amounts or timestamps silently corrupt.

Compare across canary vs baseline:

- Serialized forms of decimals, UUIDs, timestamps, and binaries.
- Schema defaults and unknown-field behavior.
- Query result sets, keys, and versions.
- Pagination cursors and sort order.
- CAS conditions and transaction receipts.
- Idempotency across retries.
- Read-your-writes / monotonic-read guarantees where promised.
- Field-level encryption/decryption outputs.
- Downstream change-event formats.

**A security patch rollout succeeds only when business correctness holds**, not merely when pods pass health probes.

## 30. Feature flags for newly bundled behaviors

Driver or server upgrades sometimes bundle new features:

```text
Feature X:
    advanced query pushdown
    new script API
    new authentication mechanism
    new index type
```

Keep optional features off while applying the security patch:

```text
Patch binary/library first
    -> establish stable baseline
    -> enable feature on canary
    -> evaluate separately
```

Benefits:

- Fewer moving parts per deploy.
- Faster fault isolation.
- Clean kill switch for the new capability.
- Separates security remediation from performance tuning.

Note: never hide a **mandatory security fix** behind a feature flag that allows reverting indefinitely to vulnerable behavior. Toggling an optional capability differs completely from disabling a security patch.

## 31. How extensions expand the attack surface

An extension may introduce:

- New parsers for custom data types or commands.
- Scripting runtimes or arbitrary code execution.
- Outbound network clients.
- Filesystem read/write paths.
- Access to in-process credentials, environment variables, and memory.
- Registration of custom commands or procedures.
- Authentication and authorization hooks.
- Private thread, CPU, and memory pools.
- Native code and ABI dependencies.
- Auto-update or remote download mechanisms.
- Remote management APIs.
- Diagnostic loggers capturing sensitive payloads.

Even a tiny few-hundred-line plugin **runs inside a high-privilege process**, creating a blast radius vastly larger than its code size.

## 32. Classifying extensions by trust boundary

| Type | Where it runs | Typical risks |
| --- | --- | --- |
| Server module/plugin | Inside the DB process | Memory/process privileges, crashes, full data access |
| Server-side UDF/script | Inside engine sandbox/runtime | CPU, memory, code execution, access bypasses |
| Search plugin | Search/DB node | Parser, network, and code permissions |
| Driver plugin/interceptor | Inside the Java app process | Credentials, query payloads, TLS hooks |
| CDC connector/transformer | Connector worker | Source reads, data egress, replay bugs |
| Backup/export extension | Ops runner / control plane | Admin control, file/cloud storage access |
| Authentication extension | Auth boundary | Auth bypass and privilege escalation |
| Monitoring/exporter | Sidecar/agent | Admin APIs, secrets, high-cardinality leaks |
| Managed-service integration | Provider-managed component | Cross-role trust, API scopes, data egress |

Evaluate every extension by **where it executes and what it can touch**, not its marketing summary.

## 33. Questions to answer before installing a plugin or module

1. Who publishes and maintains the extension?
2. Is the package origin verified?
3. Do checksums, signatures, and provenance pass policy?
4. Which exact server, driver, and JDK versions are supported?
5. Is there a security advisory process and timely patch history?
6. Does it ship native code or execute inside the DB process?
7. Which roles, filesystem paths, and network endpoints does it require?
8. Can it read the entire database or only scoped collections?
9. Can it spawn OS commands, sockets, or background threads?
10. Are per-execution CPU, memory, and timeout caps enforced?
11. Could a bug crash the database or stall its event loop?
12. Does it avoid leaking sensitive payloads through logs or events?
13. Does it introduce custom on-disk data or index formats?
14. Can it be disabled or removed cleanly without data loss?
15. Who owns ongoing operations and future CVE triage?
16. Are runtime controls blocking unapproved dynamic plugin loading?

If critical answers are missing, keep the extension **disabled** until concrete evidence exists.

## 34. Applying least privilege to the extension itself

Never run an extension under the installer's or server's full DB-admin privileges when finer boundaries are available.

For example, a CDC transformer needs:

```text
READ approved change events
WRITE approved broker topic
WRITE own checkpoint
```

It does not need:

```text
WRITE source business records
MANAGE database users
EXPORT unrelated collections
EXECUTE arbitrary OS commands
```

For in-process extensions lacking strict OS/runtime sandboxing, nominal config limits still leave **the extension inheriting the database process's capabilities**. Where that trust boundary is unacceptable, run the extension outside the database in an isolated external service.

## 35. Supply-chain security for extensions

Verify:

```text
Publisher identity
Source/release provenance
Artifact checksum/signature
Dependency tree and SBOM
License and maintenance status
Known vulnerabilities
Reproducibility/build process
Distribution and update channel
```

Never fetch modules dynamically from arbitrary URLs in startup scripts without verification.

When building extensions from source:

- Pin reviewed commits or tags.
- Build inside controlled CI pipelines.
- Audit dependency versions.
- Review native compilers and toolchains where used.
- Scan compiled binaries and dependencies per policy.
- Record immutable artifact digests.
- Sign and distribute via an approved artifact registry.
- Never allow production nodes to run `curl | sh` or pull unverified code from the Internet.

## 36. Redis modules: in-process execution risks

Redis modules add custom data structures and commands, often compiled as native libraries linked straight into the Redis server process.

Evaluate:

- Compatibility between Redis server version and module version.
- Module ABI/API compatibility and CPU architecture.
- Load/unload controls and who holds permission to load modules.
- Command ACL categories and permissions.
- Memory accounting and fragmentation impact.
- Persistence compatibility across RDB and AOF.
- Replication and Redis Cluster behavior.
- Eviction and TTL semantics.
- Failover handling.
- Impact on module-owned data formats if downgraded or removed.
- Crash isolation: a buggy module can segfault the entire Redis server.
- Rolling upgrade compatibility across cluster nodes.

**Disabling a module** may still leave unreadable custom-typed keys behind; stripping a module blindly risks data loss or startup failure unless you have an export/migration plan.

## 37. Redis Lua and Functions: capability comes at a cost

A script can enforce atomic updates within a key/slot:

```lua
local existing = redis.call("GET", KEYS[1])

if existing == ARGV[1] then
    return "NO_CHANGE"
end

redis.call("SET", KEYS[1], ARGV[1])
return "UPDATED"
```

Points to verify:

- Long-running scripts stall single-threaded/main event-loop latency.
- Command permissions and ACL interaction vary across Redis versions and execution modes.
- Key-access and cluster hash-slot constraints.
- Blocking scripts from invoking dangerous commands.
- Validating and bounding all `KEYS`/`ARGV` inputs.
- Preventing loops or large payloads from spiking CPU/memory.
- Ensuring script arguments/returns do not leak secrets into slow logs or monitoring.
- Impact of script rollouts on behavior and idempotency.
- How reloads, restarts, and failovers affect cached functions.

Never grant broad scripting privileges just to implement a simple atomic counter when native commands or reviewed, narrowly scoped server operations suffice.

## 38. Redis ACLs do not replace module security testing

Redis ACLs restrict commands and key patterns, yet modules can register brand-new commands or manipulate keys unexpectedly.

Verify explicitly:

```text
User reader can GET approved key.
User reader cannot call module write/admin commands.
User writer can perform only approved module operations.
Module does not expose unexpected data through new commands.
ACL rules remain enforced after server/module upgrade.
```

Never assume `+@read` grants access solely to the read commands you audited previously once a new module registers commands under `@read`. Re-verify effective permissions on every new version.

## 39. MongoDB: driver/server upgrades and server-side features

For MongoDB, verify:

- Vendor-documented driver/server compatibility matrix.
- Authentication and TLS modes (`SCRAM`, `OIDC`, cloud IAM integrations depending on environment).
- Wire protocol and cluster topology behavior.
- Read concern and write concern defaults.
- Retryable reads/writes and multi-document transaction semantics.
- Change streams and resume tokens.
- Query plans, collations, and TTL indexes.
- Replica set and sharded cluster upgrade sequencing.
- Server feature compatibility version (`FCV`) settings.
- Newly enabled aggregation operators or stages.

Server-side aggregation expressions and JavaScript-related features are **built into the product rather than third-party plugins**, yet whenever features execute expressions or code server-side, carefully evaluate permissions, resource caps, stability, and input safety.

Do not confuse managed Atlas triggers/integrations with native core server plugins on self-managed MongoDB; their deployment, identity, and trust boundaries differ completely.

## 40. MongoDB: change streams after upgrades

A CDC consumer often tracks:

```text
resumeToken
lastAppliedAggregateRevision
targetProjectionCheckpoint
```

After upgrading the server or driver, verify:

- Can consumers still resume from legacy tokens within the oplog window?
- Did event ordering or metadata fields change?
- Did event schemas introduce new fields?
- Are large transactions and transaction events handled properly?
- Are zero events dropped across reconnects?
- Do replays avoid applying duplicate business side effects?
- Are deletes and tombstones processed accurately?
- Does consumer lag stay comfortably inside oplog retention?

If resumption breaks, never reset the consumer silently to “latest” and drop missed changes. Execute a verified recovery, backfill, and reconciliation plan.

## 41. Cassandra/ScyllaDB: server and Java driver alignment

Check:

- Native protocol compatibility and topology discovery.
- Authentication and role-based authorization configs.
- TLS settings, cipher suites, and certificate checks.
- Prepared statement caching and schema-agreement behavior.
- Consistency levels, retry policies, and speculative execution.
- Lightweight Transactions (LWT/CAS) outcomes and write timeouts.
- Paging state binary compatibility across driver/server versions.
- Compaction strategies and tombstone handling.
- Connection pooling and native transport settings.
- CDC formats, connector versions, and segment retention.
- Rolling restarts, repairs, and streaming bandwidth impact.

Never assume a working `SELECT` proves `IF NOT EXISTS`, CAS, batches, and read consistency survived untouched.

## 42. Cassandra/ScyllaDB: UDFs, UDAs, and custom extensions

Some wide-column engines/editions support user-defined functions/aggregates (UDFs/UDAs) or custom authenticators/authorizers—capabilities vary significantly across Cassandra, ScyllaDB, and editions.

Ask:

- Is the feature enabled and officially supported for production?
- What sandbox isolates execution?
- Are CPU timeouts and heap limits enforced?
- Can bad inputs overload coordinator or replica CPUs?
- Can code access the filesystem, sockets, or arbitrary Java/native classes?
- Who is authorized to create, alter, or drop functions?
- Which sensitive fields flow through the function?
- Could updates break serialization or deterministic query behavior?
- How do mixed-version nodes behave during rolling upgrades?
- Was it tested against malformed and boundary inputs?

If the database lacks a trustworthy sandbox for custom code, move that logic into **isolated application or worker services** outside the DB process.

## 43. Custom authenticators and authorizers are ultra-sensitive extensions

An auth extension directly controls the front door:

- Receives raw credentials and tokens.
- Governs table/collection access across all tenants.
- Emits or suppresses audit records.
- Allows or rejects every connection.
- Risks failing open if external dependencies time out.

Require:

- Sourcing strictly from approved vendors/repositories.
- Independent security code review.
- Explicit fail-closed behavior when authentication fails per contract.
- End-to-end testing across every principal class: reader, writer, migrator, admin.
- Testing revocation, key rotation, and role inheritance.
- Chaos testing when the upstream identity provider times out.
- Break-glass recovery paths independent of the custom extension.
- Continuous monitoring of denied logins and unexpected privilege escalations.

**A flaw inside an auth extension is far more severe than a query-plugin bug** because it sits directly on the trust boundary.

## 44. DynamoDB: server patching belongs to the managed provider

On managed NoSQL platforms like DynamoDB, customers **do not patch underlying server binaries** on provider infrastructure.

Customers still own:

- AWS SDK and Java application dependencies.
- IAM roles, trust policies, conditions, and credentials.
- Table/index schemas and configurable encryption options.
- VPC endpoint policies where used.
- Application query, consistency, and idempotency semantics.
- Lambda functions and stream-connector runtimes.
- Data lifecycles, backups, restores, and retention policies.
- Monitoring, alerting, and incident response.
- Provider-hosted integrations or extension-like triggers configured by the customer.

When a provider advisory lands, examine **shared responsibility**, maintenance notices, and customer-side actions required rather than planning server rolling restarts you do not control.

## 45. Managed services do not absolve extension and integration security

Consider a pipeline:

```text
DynamoDB Streams
    -> event source integration
    -> Java/Lambda consumer
    -> data warehouse/search index
```

The provider patches DynamoDB's servers, yet:

- The consumer's IAM role may hold excessive permissions.
- Stream payloads may expose PII.
- The consumer runtime or SDK may carry unpatched CVEs.
- Transformation logic may contain bugs.
- Target S3 buckets or DLQs may be unencrypted or public.
- Retries may double-process payments.
- Consumer lag may leave projections stale or incomplete.
- Backup/export grants may be abused.

Map **shared responsibility** explicitly across every pipeline link—never stop at the word “managed.”

## 46. Elasticsearch/OpenSearch: plugins and scripts

In search/read-model clusters paired with NoSQL, plugins can:

- Add custom analyzers and tokenizers.
- Integrate external authentication providers.
- Register ingest pipelines and processors.
- Alter query or aggregation behavior.
- Introduce extra Java dependencies or native code.
- Execute embedded script engines.

Evaluate:

- Exact compatibility with your distribution and patch version.
- Transitive plugin dependencies and licensing.
- Node restart and rolling installation requirements.
- Scripting sandboxes, permitted contexts, and resource limits.
- Security-plugin role and index-privilege interactions.
- Stored scripts and cross-tenant data leakage risks.
- Custom index mappings and segment format dependencies.
- Query latency and cluster stability impact.
- Reindexing or rollback difficulty if the plugin creates custom index data.

A plugin's presence in a marketplace or directory never certifies compliance with your organization's security standards.

## 47. Graph database procedures and traversal extensions

In graph stores, stored procedures and plugins frequently execute with privileges exceeding ordinary query permissions.

Risks:

- Arbitrary code execution inside the graph server.
- Reading labels or properties beyond the caller's authorized subgraph.
- Unbounded fan-out traversals exhausting heap/CPU.
- Filesystem import/export or outbound HTTP calls.
- Property-level PII disclosure.
- Bypassing row/node-level procedure checks.
- Behavioral differences across editions and versions.

Enforce procedure allowlists, strict input validation, per-procedure authorization where supported, tight resource budgets, and separate external services for privileged operations.

## 48. CDC connectors: out-of-database extensions remain high-risk

A connector processes millions of records:

```text
NoSQL source
    -> CDC connector
    -> converter/transform
    -> broker
    -> sink
```

Risks:

- Overprivileged source credentials.
- Dynamically loaded Single Message Transforms (SMTs) and converters.
- Misconfigured sink destinations writing to the wrong tenant, bucket, or topic.
- DLQs retaining raw unredacted PII.
- Broken retry and deduplication semantics.
- Reset checkpoints causing silent data loss or massive replay storms.
- Connector upgrades silently altering schema mappings.
- Plugin classpath pulling in vulnerable transitive libraries.

When patching connectors, test **end-to-end data fidelity**, never merely connector task status `RUNNING`.

## 49. Extensions loaded dynamically after startup

Another supply-chain blind spot:

```text
Server starts from approved image.
Operator or process loads plugin from an external path.
```

Now the build-time image SBOM no longer matches live running code.

Require:

- Strict allowlists of permitted modules and plugins.
- Tightly restricted runtime load/unload permissions.
- Correlation between image/manifest digests and live module inventories.
- Auditing on every plugin load or config change.
- Disabling dynamic plugin loading where engine supports it and dynamic loads aren't needed.
- Network egress restrictions.
- Read-only mounts and immutable filesystems where applicable.
- Alerts whenever an unrecognized module loads.
- Continuous reconciliation between runtime modules and approved inventories.

Never scan a container image once at build time and assume extensions cannot change at runtime.

## 50. Sandboxes, quotas, and resource limits

When an extension runs inside the database or worker:

```text
One expensive script
    -> CPU 100%
    -> event loop/worker blocked
    -> p99 spike
    -> client retries
    -> additional load
```

Enforce limits on:

- CPU time and per-command timeouts.
- Memory budgets and allocation caps.
- Allowed filesystem I/O and network egress.
- Maximum concurrent executions.
- Input and output payload sizes.
- Loop iterations and recursion depth.
- End-to-end request deadlines.
- Clean cancellation behavior.
- Cross-tenant resource isolation.
- Failover and restart blast radius.
- Containment policy when an extension panics or crashes.

If the database engine lacks reliable sandboxing and quotas, move the extension out into an OS/container-sandboxed microservice.

## 51. Plugin vulnerabilities can turn into data breaches

Example flow:

```text
Public query parameter
    -> application query
    -> extension parser
    -> untrusted input parsed in privileged process
```

Attackers target:

- Malformed payloads and parser edge cases.
- CPU/memory exhaustion.
- Exposed administrative commands.
- Script injection when apps interpolate user input into executable code.
- Filesystem/network pivots through weak sandboxes.
- Cross-tenant data reads via plugin helpers.
- Silent exfiltration over plugin telemetry or callbacks.

Defenses:

```text
Validate input at API boundary.
Use parameterized/safe APIs where available.
Do not interpolate user input as executable script.
Limit extension privileges.
Disable unused plugin capabilities.
Apply patches and monitor.
```

This is defensive threat modeling; you never need weaponized exploit payloads to establish patching accountability.

## 52. Extension compatibility goes beyond version numbers

A module matching the server's binary version can still break:

- On-disk persistence and encoding.
- Replication and cluster failover.
- ACL and permission checks.
- Query output shapes and schemas.
- Operational metrics.
- Backup and restore workflows.
- CDC replay continuity.
- Memory and CPU budgets.
- Concurrency and thread safety.
- Multi-region replication behavior.
- Upgrade and downgrade paths.

Checking `PING` or seeing “plugin loaded successfully” **is never enough**. Exercise full business and failure paths involving the extension.

## 53. Evaluating extension benefits requires an explicit baseline comparison

Suppose a team proposes a server-side analytics UDF to avoid shipping records over the network.

Compare both models:

```text
Without extension:
    Query -> read data -> Java computes -> response.

With extension:
    Query -> server-side function -> response.
```

Measure and weigh:

- Net change in database-node CPU and latency?
- Actual network bytes saved?
- Risk of creating hot keys or hot partitions?
- Impact on query p95/p99?
- Resource contention against core transactional workloads?
- Ability to sandbox under least privilege?
- Risk of disclosing out-of-scope data?
- Determinism and idempotency guarantees?
- Rollback feasibility if function logic proves buggy?
- Ongoing maintenance and security patching commitment?

**Saving network bandwidth never justifies executing unguarded custom logic inside the database process.**

## 54. Feature flags do not neutralize bugs if the code still executes

A flag like:

```text
enableNewSearchPlugin=false
```

may steer main app code away from calling the plugin, yet:

- The binary still loads into the server process.
- The plugin may register startup hooks or HTTP endpoints.
- Other callers might invoke its command directly.
- Admin APIs might toggle it on dynamically.
- Vulnerable transitive libraries remain in memory.

An application feature flag **reduces routine invocation**, not necessarily **total attack surface**.

To eliminate exposure, verify the command, route, or plugin is genuinely disabled/unloaded and blocked by access policies according to product documentation.

## 55. Measure security and performance of plugins together

An extension might improve:

```text
p99 query: 400ms -> 80ms
```

while introducing:

```text
DB CPU +60%
Memory +2GB/node
New network egress endpoint
New library with unresolved security advisory
Requires admin-like privileges
```

Decision table:

| Dimension | Before | After | Acceptable? |
| --- | --- | --- | --- |
| Business correctness | Verified | Must stay preserved | Mandatory |
| Query latency | 400ms | 80ms | Benefit |
| DB CPU | 50% | 85% | Needs headroom check |
| Security permissions | Reader | Admin-like | Major red flag |
| Dependency risk | Known | Unmaintained plugin | Candidate for rejection |
| Recovery | Simple rebuild | Custom format | Needs recovery plan |
| Operations | Standard | Bespoke procedures | Higher ops cost |

Never approve an extension solely from the p99 row.

## 56. Pre-approval extension review template

Review record:

```yaml
extension:
  name: "example-search-processor"
  version: "<approved-version>"
  artifactDigest: "<sha256>"
  publisher: "approved-upstream"
  maintainer: "search-team"
  purpose: "normalize search text"
  runtime: "server-process"
  access:
    dataScope: "catalog-index-only"
    filesystem: "none-required"
    networkEgress: "none-required"
    adminPrivilege: false
  dependencies:
    sbomPresent: true
    securityAdvisoriesReviewed: true
  compatibility:
    serverVersionRange: "<vendor-verified>"
    rollingUpgradeSupported: "<verified>"
    storageFormatImpact: "<assessed>"
  tests:
    performance: "required"
    isolation: "required"
    negativePermissions: "required"
    failover: "required"
    dataCorrectness: "required"
  rollout:
    canary: true
    disablePlan: "documented"
    rollbackDataCaveats: "documented"
  review:
    securityOwner: "security-team"
    operationsOwner: "database-team"
    reviewDate: "YYYY-MM-DD"
```

This is a **governance template**, not an engine configuration schema.

## 57. Three trust tiers for evaluating plugin risk

Practical classification:

**Tier A — Built-in engine features**

- Maintained directly by the database vendor.
- Fewer external supply-chain dependencies.
- Still capable of security or performance side effects.
- Still require privilege and input validation reviews.

**Tier B — Vendor- or supported-partner-published extensions**

- Backed by formal support and patching channels.
- Clearer compatibility guarantees.
- Never exempt from security review.
- Require careful privilege and cost analysis.

**Tier C — Custom or community plugins**

- Often demand deep source/binary auditing.
- Risk of slow or abandoned CVE response.
- Can lag behind major server upgrades.
- Bring broader transitive supply-chain trees.
- Require explicit owners, comprehensive tests, and an exit plan.

This is a guide rather than an absolute rule: a buggy built-in feature can still be dangerous, whereas a tightly reviewed, isolated custom service can be perfectly sound.

## 58. Java application plugins and instrumentation agents

Servers are not the only layer loading extensions. Java processes routinely load:

```text
APM Java agent
Serializer extension
Driver interceptor
Custom authentication plugin
Logging/metrics agent
Native library
```

An in-JVM agent generally observes:

- Connection strings.
- Query parameters.
- In-memory credentials if poorly isolated.
- Response payloads.
- Stack traces.
- Network destinations.

After a driver upgrade, incompatible bytecode instrumentation can trigger:

- Connection failures.
- CPU/GC spikes.
- Dropped traces.
- Accidental logging of sensitive inputs.
- Unexpected classpath conflicts.

Audit agent versions, telemetry destinations, sampling/redaction configs, version pinning, and clean disable/rollback controls.

## 59. Eliminate unguarded dynamic plugin discovery

Frameworks and drivers often use `ServiceLoader`, classpath scanning, or external plugin directories. Dropping an unexpected JAR onto that path loads unreviewed code with zero explicit import.

Defenses:

- Lock down the runtime classpath.
- Never mount plugin folders writable by untrusted processes.
- Deploy exclusively signed/approved immutable artifacts.
- Inventory every loaded plugin at runtime.
- Audit `META-INF/services` provider configs.
- Forbid unpinned `latest` resolution in builds.
- Decouple optional plugins from the core runtime wherever possible.

Supply-chain security must guard **every dynamic loading hook**, not just static build manifests.

## 60. Separate emergency security patches from feature rollouts

When facing an urgent CVE while a product team wants to enable a new plugin:

```text
Security objective:
    remove exposed vulnerable behavior quickly.

Feature objective:
    enable new capability with performance gains.
```

Best practice:

1. Ship the minimal patch needed to close exposure.
2. Keep unrelated new extensions disabled.
3. Verify security and business-correctness gates.
4. Roll out the new extension in a separate, subsequent change.
5. Never delay an urgent security fix to wait for experimental feature tuning.
6. If the extension itself introduces the vulnerability, disable or remove it immediately where contracts allow.

Changing one variable at a time speeds recovery and pinpoints root causes cleanly.

## 61. End-to-end workflow from advisory to production

```mermaid
flowchart TD
    A[New advisory / inventory finding] --> B[Verify affected runtime versions]
    B --> C{Applicable and exposed?}
    C -->|No, with evidence| D[Record not-affected decision]
    C -->|Yes or uncertain| E[Risk triage and assign owner]
    E --> F[Choose fix / mitigation / upgrade path]
    F --> G[Compatibility and extension assessment]
    G --> H[Preflight backup / staging tests]
    H --> I[Canary or rolling deployment]
    I --> J{Security + correctness + SLO gates}
    J -->|Pass| K[Expand rollout and verify fleet]
    J -->|Fail| L[Stop / contain / supported rollback]
    L --> F
    K --> M[Audit, inventory update, close with evidence]
```

Never skip the `uncertain` branch: missing proof never equals safety.

## 62. Step-by-step verification of a patched driver

Verification chain:

```text
Source dependency change
    -> resolved classpath
    -> built artifact
    -> container image digest
    -> deployed pod/process
    -> runtime driver version and behavior
```

In a Gradle project, an **illustrative command to inspect resolved dependencies** (not a mandate to run it blindly as step 4):

```bash
./gradlew dependencies --configuration runtimeClasspath
```

To see why a specific version won resolution, inspect dependency insight on the target configuration matching your Gradle version.

Never check only `compileClasspath` when vulnerable dependencies appear on the runtime classpath.

For fat JARs and native images, inspect actual packaged contents and metadata rather than trusting lockfiles alone.

## 63. Pinned versions and reproducibility

Unpinned dependencies:

```text
driver: latest.release
plugin: always download newest at startup
```

allow identical commits to emit completely different artifacts across builds, causing:

- Harder incident forensics.
- Unreliable rollbacks.
- Unprovable test coverage.
- Elevated supply-chain risk.
- Unreviewed breaking upgrades landing automatically.

Better discipline:

- Pin approved versions and immutable digests.
- Use lockfiles and BOMs where supported.
- Automate dependency-update PRs for controlled review.
- Verify SBOMs and signatures prior to merge.
- Never auto-deploy unverified builds to production.
- Record build provenance.
- Maintain a regular update cadence so pinning never turns into running EOL software forever.

**Pinning does not freeze software permanently; it makes every change deliberate and verifiable.**

## 64. Operational version manifest example

Illustrative desired-state YAML (not a vendor-specific schema):

```yaml
workload: order-service
environment: production
imageDigest: "sha256:<immutable-image-digest>"
java:
  runtime: "<approved-jdk-build>"
  driver:
    artifact: "<group:artifact>"
    version: "<approved-version>"
database:
  product: "<engine>"
  serverBuild: "<approved-build>"
  topology: "replicated"
  compatibilityPolicy: "<vendor-upgrade-guide>"
extensions:
  - name: "<extension-name>"
    version: "<approved-version>"
    digest: "sha256:<immutable-digest>"
    permissions: "read-approved-data-only"
security:
  tls: "required-and-verified"
  auth: "workload-identity"
  role: "order-command-prod"
  riskAssessmentId: "SEC-CHANGE-EXAMPLE"
rollout:
  strategy: "canary-or-vendor-supported-rolling"
  rollbackBoundary: "before-irreversible-format-change"
```

Always reconcile live runtime inventories against this manifest rather than assuming desired state matches reality.

## 65. Guarding least privilege during patch rollouts

A classic scenario:

```text
New driver starts using a previously unused metadata operation.
Application gets Unauthorized.
```

Never respond by granting:

```text
dbAdmin or clusterAdmin
```

Instead:

1. Identify the exact denied operation and resource.
2. Determine whether the business workload actually needs it.
3. Review driver upgrade notes and default behavioral changes.
4. Check whether client configuration can disable the unneeded call.
5. If genuinely required, grant the narrowest permission possible.
6. Run positive and negative authorization tests.
7. Audit role inheritance and trust scopes.
8. Record rationale and ownership in policy-as-code.

**A driver patch is never justification for escalating into admin privileges.**

## 66. New feature configs can open unexpected data-access paths

A new extension or query capability might allow:

```text
READ on search projection
    -> join / lookup into source collection
```

If the service account holds broad read rights, the app can accidentally start returning sensitive fields never exposed previously.

Verify:

- Audit every data path unlocked by the new feature.
- Test cross-tenant and field-level exposure.
- Verify query and stored-procedure permissions.
- Block unsafe raw user-provided expressions.
- Redact sensitive values in logs and projections.
- Enforce checks at both database and application layers.
- Trace data lineage across CDC, search, and caches.

Just because a feature is branded as a “search extension” does not make it harmless to data confidentiality.

## 67. Post-patch backup and restore validation

Include in validation:

```text
Backup created before upgrade
    -> restore into isolated target per supported path.

Backup created after upgrade
    -> restore into supported target version.

Check:
    data counts and representative hashes
    indexes/constraints
    authentication and roles
    encryption keys
    tenant isolation
    CDC/outbox resume plan
```

Never assume every backup restores cleanly onto any major version. When extensions create custom data types or index formats, recovery may depend strictly on matching plugin versions.

Before retiring an extension, test **exporting or migrating custom-formatted data** beforehand.

## 68. When blue-green migration beats in-place rolling upgrades

Rolling upgrades are unsuitable when:

- Server major versions disallow mixed-version clusters.
- Storage format changes cannot downgrade.
- Extensions require full data/index rebuilds.
- Data models or indexes undergo breaking migrations.
- CDC connectors cannot parse both old and new log formats simultaneously.
- Business demands instant revert capability unavailable in-place.

Blue-green workflow:

```text
Old cluster
    -> snapshot/backfill
    -> CDC incremental catch-up
    -> validate source/target
    -> route canary traffic
    -> controlled cutover
    -> decommission old after safety window
```

Even blue-green does not solve consistency automatically:

- Dual-writes risk partial failures.
- CDC lag or gaps drop updates.
- Deletes and tombstones must replicate cleanly.
- Queries and indexes must be reconciled.
- Cutover can trigger write conflicts.
- Reverting after live writes on green requires reverse sync or business recovery plans.

**Blue-green gives you two clusters, not automatic zero data loss.**

## 69. Idempotency during server and driver failovers

During rolling restarts:

```text
Client sends INSERT/UPDATE.
Server commits.
Connection drops before ACK.
Client retries.
```

Non-idempotent updates such as:

```text
balance += 100
```

or:

```text
create shipment
```

can duplicate side effects on retry.

Enforce:

- Stable operation IDs.
- Conditional writes / CAS where appropriate.
- Deduplication ledgers paired with transaction boundaries.
- Authoritative receipt lookups on `UNKNOWN` commit outcomes.
- Bounded retry budgets and backoff.
- Never toggle `retry all writes` blindly.
- Test crashing right between DB commit and response transmission.

**A failover test showing HTTP 200 at the end does not prove zero duplicate business effects.**

## 70. Replication and read-after-write guarantees post-upgrade

A client switches from node A to node B:

```text
Write ACK at A.
Read from B before B caught up.
```

Driver or server upgrades can quietly alter default read preferences or topology selection.

Where APIs promise read-your-writes:

- Propagate causal/session tokens or `minVersion`.
- Read from an authoritative source or replica meeting the session bound.
- Never serve stale caches or lagging replicas as guaranteed RYW.
- Define cross-region and failover guarantees clearly.
- Test under injected replication lag.
- Watch for read-consistency regressions.
- Never weaken consistency just to recover p99 latency after a patch.

Driver patches are security changes, yet **data visibility guarantees** remain mandatory acceptance criteria.

## 71. CDC checkpoints and replay across patches

Continuous connector pipeline:

```text
Source changes
    -> checkpoint/resume token
    -> target projection
```

When patching:

1. Record committed checkpoint positions.
2. Confirm source log/oplog retention covers downtime.
3. Stop and upgrade consumers per supported semantics.
4. Restart and monitor re-read event counts.
5. Deduplicate by `eventId` / business operation ID.
6. Check for gaps and out-of-order events within scopes.
7. Track consumer lag until it returns to baseline.
8. Reconcile source vs target revisions and hashes.
9. Verify deletes and tombstones never resurrect.
10. Never advance offsets before target effects commit.

Never wipe state or checkpoints blindly on compatibility errors “to start fresh” without an approved backfill plan.

## 72. Failure testing extension features

Exercise failure scenarios on critical extensions:

```text
Plugin fails to load.
Plugin crashes mid-request.
Plugin returns invalid/corrupted output.
Plugin runs too slowly.
Plugin uses too much memory.
Permission check denies a command.
One node has old plugin, another has new.
Plugin loses access to its external service.
Backup restored without expected plugin.
```

Design expectations:

- Fail explicitly rather than returning fake success.
- Never escalate to admin rights to keep a plugin running.
- Never bypass authorization.
- Enforce tight CPU/memory bounds.
- Trigger alerts with clear owners.
- Keep persisted data uncorrupted.
- Maintain supported failover and recovery paths.

A plugin capable of crashing the database server likely belongs isolated outside production regardless of how well happy-path benchmarks look.

## 73. Post-patch observability integration

Key telemetry signals:

```text
security_advisories_open_by_component
runtime_component_version_mismatch
unsupported_component_count
unapproved_extensions_loaded
credential_authentication_failures
authorization_denied_rate
tls_handshake_errors
unexpected_admin_operations

database_node_health
primary_elections_or_topology_changes
replication_lag
quorum_or_write_availability
query_latency_p95_p99
connection_pool_wait
client_retries_and_timeouts
unknown_write_outcomes

cdc_source_to_target_lag
cdc_resume_failures
processed_event_duplicates
data_reconciliation_mismatches
backup_restore_validation_age

plugin_load_failures
plugin_execution_latency
plugin_cpu_memory_usage
plugin_permission_denials
extension_specific_errors
```

Metric names above are illustrative; map them to the telemetry fields exposed by your actual stack.

## 74. Separating client-side metrics from server-side metrics

A Java API shows:

```text
Client p99 = 950ms.
Server query p99 = 40ms.
```

Post-patch causes may include:

- Driver connection-pool wait times.
- TLS handshakes and reconnects.
- DNS or topology-refresh delays.
- Auth token refresh pauses.
- Client-side retry loops.
- Codec/serialization regressions.
- JVM GC pressure.
- Network routing changes.

Looking only at server query latency blinds you to driver regressions; conversely, rising client p99 does not prove the server query planner regressed.

Measure both **end-to-end client traces** and **server execution spans** across matching correlation windows.

## 75. Security telemetry and privacy

When debugging a troublesome patch, never switch on raw query logging carelessly. Logs and profilers can capture:

```text
Credentials
Connection strings
User IDs and tenant IDs
PII payload
Payment data
Auth tokens
Server-side script inputs
```

Practice:

- Redact secrets and sensitive literals.
- Log query shapes/fingerprints rather than raw values.
- Record principal/action/resource/decision cleanly.
- Restrict log access and retention.
- Keep high-cardinality `tenantId` and `orderId` values out of metric labels.
- Correlate app and DB diagnostics via trace IDs.
- Audit who enabled profiling modes.
- Turn off elevated diagnostics as soon as investigation ends.

**A security patch must never open a fresh data leak through logs or telemetry.**

## 76. Java 17: runnable rollout-gate example

This example illustrates expressing **pre-rollout gating rules** in code. It does not detect real CVEs, query providers, or replace a full policy/CI pipeline; boolean flags must come from verified test runs and evidence.

```java
import java.util.ArrayList;
import java.util.List;

public final class NoSqlPatchRolloutGate {

    record Evidence(
            boolean approvedArtifact,
            boolean fixedVersionVerified,
            boolean driverServerCompatible,
            boolean extensionCompatibilityVerified,
            boolean authAndTlsTestsPassed,
            boolean readWriteCorrectnessPassed,
            boolean failoverTestsPassed,
            boolean backupRestoreTested,
            boolean rollbackOrRecoveryDocumented,
            boolean ownerApproved) {
    }

    static List<String> blockers(Evidence e) {
        List<String> result = new ArrayList<>();

        if (!e.approvedArtifact()) {
            result.add("Artifact provenance not approved");
        }
        if (!e.fixedVersionVerified()) {
            result.add("Fixed runtime version not verified");
        }
        if (!e.driverServerCompatible()) {
            result.add("Driver/server compatibility unverified");
        }
        if (!e.extensionCompatibilityVerified()) {
            result.add("Extension compatibility unverified");
        }
        if (!e.authAndTlsTestsPassed()) {
            result.add("Auth/TLS regression tests failed");
        }
        if (!e.readWriteCorrectnessPassed()) {
            result.add("Read/write correctness tests failed");
        }
        if (!e.failoverTestsPassed()) {
            result.add("Failover tests failed");
        }
        if (!e.backupRestoreTested()) {
            result.add("Backup/restore evidence missing");
        }
        if (!e.rollbackOrRecoveryDocumented()) {
            result.add("Recovery plan missing");
        }
        if (!e.ownerApproved()) {
            result.add("Owner approval missing");
        }
        return result;
    }

    public static void main(String[] args) {
        Evidence evidence = new Evidence(
                true,  // approved artifact digest
                true,  // runtime fixed version
                true,  // driver/server compatibility
                false, // plugin compatibility not verified
                true,  // auth and TLS
                true,  // business correctness
                true,  // failover
                true,  // restore exercise
                true,  // recovery plan
                true   // approved change
        );

        List<String> findings = blockers(evidence);

        if (findings.isEmpty()) {
            System.out.println("ROLLOUT_GATE=PASS");
        } else {
            System.out.println("ROLLOUT_GATE=BLOCKED");
            findings.forEach(System.out::println);
        }
    }
}
```

Expected output:

```text
ROLLOUT_GATE=BLOCKED
Extension compatibility unverified
```

In real systems, `true` values must derive from artifact digests, integration tests, peer reviews, and runtime checks rather than self-declared YAML edits. Urgent emergency patches may use **time-bound waivers and compensating controls** under incident governance if a gate cannot finish immediately, preserving explicit risk accountability rather than silently flipping `false` to `true`.

## 77. Java: using drivers without leaking credentials

Conceptual Java interfaces illustrating identity checks:

```java
public interface CredentialProvider {
    Credential current() throws Exception;
}

public record Credential(
        String principal,
        char[] secret) {
}

public interface SecureNoSqlClient extends AutoCloseable {
    String authenticatedPrincipal();
    void close();
}

public final class ClientLifecycle {
    public static void verifyPrincipal(
            SecureNoSqlClient client,
            String expectedPrincipal) {

        if (!expectedPrincipal.equals(
                client.authenticatedPrincipal())) {
            throw new IllegalStateException(
                "Unexpected runtime database identity");
        }
    }
}
```

These types are illustrative interfaces, not universal driver APIs. Goals:

- Confirm the active **workload identity**.
- Never log passwords or tokens.
- Avoid admin fallbacks.
- Support credential rotation and pool recycling cleanly.
- Verify client shutdown and replacement timing.

In production, rely on official SDK/driver credential providers rather than storing long-lived secrets inside custom wrapper classes.

## 78. Writing a reproducible compatibility test specification

Example test spec:

```yaml
testId: "order-cas-after-driver-patch"
client:
  jdk: "<approved-build>"
  driver: "<candidate-version>"
server:
  engine: "<product>"
  version: "<target-build>"
  topology: "replicated"
feature:
  extension: "<enabled-or-disabled>"
scenario:
  concurrentWriters: 10
  operation: "conditional-order-update"
  failureInjection: "drop-response-after-commit"
expect:
  noLostUpdate: true
  noDuplicateEffect: true
  unauthorizedCommandsDenied: true
  allWriteOutcomesReconciled: true
```

A scenario like this catches vastly more issues than:

```text
ping database -> success
```

because it directly tests fault-prone business paths across driver/server upgrades.

## 79. Security patch test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Driver carries a flagged vulnerable dependency | Patched artifact verified |
| T02 | Fat JAR bundles an older transitive copy | Caught during runtime packaging checks |
| T03 | Stale pod survives rollout | Runtime fleet inventory alerts mismatch |
| T04 | Server node missed patch | Fleet/version mismatch alert fires |
| T05 | Mixed-version replicas | Uses solely vendor-supported upgrade path |
| T06 | Primary failover during write commit | Zero duplicate business effects |
| T07 | Client loses commit ACK | `UNKNOWN` operation reconciled cleanly |
| T08 | Stricter auth default | Never fails open or falls back to admin |
| T09 | TLS certificate rotation | Hostname and certificate validation hold |
| T10 | Privilege/role changes | Allow/deny matches exact scope |
| T11 | Driver default retry changes | No retry storms triggered |
| T12 | Driver serializer changes | Data round-trips accurately |
| T13 | Cursor/pagination changes | Zero skipped or duplicated records |
| T14 | Read preference changes | Read-your-writes / consistency preserved |
| T15 | Index plan shifts | Performance regression measured |
| T16 | CDC restart post-patch | Clean resume, zero gaps, deduplication intact |
| T17 | Insufficient CDC retention | Fails safely with verified rebuild plan |
| T18 | Restoring pre-upgrade backups | Supported restore succeeds cleanly |
| T19 | Irreversible new storage format | Documented recovery path ready |
| T20 | Redis module version mismatch | Blocked until compatibility evidence passes |
| T21 | Long Redis script under burst load | Resource budget and latency measured |
| T22 | New module command privileges | Non-admin callers denied |
| T23 | CQL UDF or custom auth failure | Never bypasses auth or crashes node |
| T24 | Incompatible OpenSearch plugin | Rollout blocked |
| T25 | CDC transformer writes wrong tenant | Isolation and correctness checks catch it |
| T26 | Extension attempts unauthorized network egress | Blocked and alerted |
| T27 | Unapproved runtime plugin loaded | Inventory/integrity alert fires |
| T28 | Feature flag off yet command callable | Real exposure evaluated properly |
| T29 | Managed service patch event | Application/SDK compatibility verified |
| T30 | Security patch shifts query latency | Controlled before/after workload comparison |
| T31 | App image rollback | Runtime driver identity verified |
| T32 | Restore after irreversible format change | Data integrity checks pass |
| T33 | Temporary elevated patch roles | Promptly revoked and audited |
| T34 | Invalid package signature/checksum | Deployment rejected |
| T35 | Build uses unpinned `latest` | CI policy blocks unpinned artifacts |
| T36 | SIEM/profiler logs credentials | Redaction tests block leaks |
| T37 | Canary improves p99 yet leaks cross-tenant | Immediate failure and halt |
| T38 | Emergency mitigation while awaiting fix | Owned, time-boxed monitoring active |
| T39 | Extension enabled on one node in cluster | Mixed-state and failover tested |
| T40 | Plugin removed leaving custom data format | Export/migration recovery verified |

## 80. Acceptance criteria

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Accurate inventory across runtime images, nodes, and extensions | Fleet + SBOM |
| AC-02 | Advisories mapped accurately to product and version | Triage record |
| AC-03 | Risk scored by exposure and business impact | Threat model |
| AC-04 | Fixed version has verified source and artifact provenance | Vendor advisory / digest |
| AC-05 | Direct and transitive dependencies verified | Runtime classpath / SBOM |
| AC-06 | EOL/support status assigned an owner | Lifecycle register |
| AC-07 | JDK–driver–server matrix validated | Compatibility tests |
| AC-08 | Auth, TLS, and roles no weaker than baseline | Negative security tests |
| AC-09 | Zero admin fallback used during rollout | Credential tests |
| AC-10 | Driver retry and idempotency preserved | Commit ACK-loss test |
| AC-11 | Server rolling/quorum path vendor-supported | Upgrade plan + rehearsal |
| AC-12 | Mixed-version window bounded | Rollout design |
| AC-13 | Feature compatibility and format risks clear | Preflight record |
| AC-14 | Backups verified restorable | Restore drill |
| AC-15 | Rollback and downgrade limits evidenced | Recovery exercise |
| AC-16 | CDC checkpoint/resume drops zero events | Replay/gap test |
| AC-17 | Read-your-writes and freshness preserved | Consistency tests |
| AC-18 | Extensions have owners, digests, and reviews | Extension inventory |
| AC-19 | Extension privileges, data, and network scoped | Security tests |
| AC-20 | Zero unapproved dynamic plugins present | Runtime inventory |
| AC-21 | Script/UDF/module resource budgets enforced | Load/fault test |
| AC-22 | Extensions match server/plugin ABI | Vendor/integration evidence |
| AC-23 | Query performance stays within SLO | A/B / canary histograms |
| AC-24 | Business invariants preserved | Data reconciliation |
| AC-25 | Staging matches necessary topology and tenant skew | Environment review |
| AC-26 | Canary defines explicit stop/rollback gates | Deployment record |
| AC-27 | Every production pod/node verified post-rollout | Runtime version report |
| AC-28 | Managed-service provider/customer split documented | Shared-responsibility review |
| AC-29 | Exceptions are time-boxed and monitored | Risk-acceptance record |
| AC-30 | Security audits emit zero secrets or PII | Redaction test |
| AC-31 | Patch status tracks live runtime, not merely Git | Deployment verification |
| AC-32 | Closure backed by reproducible evidence | Final change report |

Exact thresholds, SLAs, and maintenance windows derive from your service SLOs, criticality, vendor constraints, and security policy.

## 81. Exercise 1: building a Java + NoSQL inventory

Architecture:

```text
3 Java APIs
1 CDC connector
1 Redis cache cluster
1 MongoDB replica set
1 search projection engine
```

Tasks:

1. Catalog runtime JDKs, Java drivers, transitives, DB nodes, modules/plugins, and connectors.
2. Assign an accountable owner to each component.
3. Define how actual runtime versions are collected (not just source manifests).
4. Choose where SBOMs and immutable image digests live.
5. Give two ways a dynamically loaded plugin could escape a build-time SBOM.
6. Design an alert catching any pod still running an unpatched version.
7. Record restore paths and vendor support/EOL status.

## 82. Exercise 2: triaging advisories in context

Hypothetical scenario:

```text
Component A: driver library, severity HIGH.
Affected code path: optional parser for untrusted input.

Application 1:
    uses parser on public requests.

Application 2:
    does not use parser but dependency bundled.

Component B:
    extension with severity MEDIUM,
    runs in DB process and has filesystem access.
```

Questions:

- What evidence proves reachability?
- Which component should be patched or disabled first?
- How do exposure and privilege level alter the priority?
- Can network isolation serve as a temporary mitigation?
- What should happen when no fixed version exists yet?
- What evidence is required before marking `NOT_AFFECTED`?
- Should the finding be deleted simply because a transitive dependency looks unused?

There is no single numeric severity answer—present reasoning and trust boundaries clearly.

## 83. Exercise 3: building a compatibility matrix

Scope:

```text
JDK current -> target
Driver current -> fixed version
Server current -> fixed version
Redis module current -> candidate version
CDC connector old -> candidate version
```

Tasks:

1. Construct an old/new compatibility matrix covering protocol, auth, and TLS.
2. Identify the vendor-supported rollout order.
3. Specify combinations to test during the mixed-version window.
4. Define the rollback boundary if storage formats change.
5. Design canary cohorts and stop conditions.
6. Verify retries, transactions, and CDC continuity.
7. Identify who holds authority to approve risk exceptions.

## 84. Exercise 4: Redis module requiring elevated privileges

A team wants to install a module accelerating aggregate queries. The module:

```text
Needs load permission from operator.
Registers several commands.
Maintains custom data type.
May allocate large memory.
```

Tasks:

- Separate installer load privileges from runtime app privileges.
- Design ACLs for the new commands.
- Check Redis failover and module presence across every node.
- Measure latency, CPU, and memory under burst loads.
- Evaluate what happens to custom-typed data if the module is removed.
- Build a rollback/migration plan.
- Verify supply-chain provenance and ongoing ownership.
- State conditions where the extension should be rejected despite faster queries.

## 85. Exercise 5: driver patch triggers `Unauthorized` errors

A service experiences:

```text
Old driver GET works.
New driver GET fails unauthorized on a metadata operation.
```

Tasks:

1. Identify the exact denied operation and resource.
2. Inspect driver defaults and version release notes.
3. Assess whether the operation is genuinely required.
4. If required, grant the narrowest permission via policy-as-code.
5. Never grant `clusterAdmin` as a quick workaround.
6. Write positive and negative permission tests.
7. Verify every pod authenticates with the expected principal.
8. Evaluate rolling back the app image if safe permissions cannot be granted yet.

## 86. Exercise 6: change stream stalls after upgrade

Scenario:

```text
Source writes continue.
CDC worker upgrade completed.
Consumer cannot resume old token.
Read model starts falling behind.
```

Tasks:

- Never skip straight to the newest offset blindly.
- Check resume-token compatibility and oplog/stream retention.
- Verify source positions and saved checkpoints.
- Execute a controlled rebuild/backfill + incremental catch-up if required.
- Guard against duplicate business effects.
- Reconcile deletes and tombstones.
- Define freshness SLOs and recovery time estimates.
- Design retention-risk alerts.

## 87. Exercise 7: rolling back after storage-format changes

A server major upgrade completes, then a critical plugin proves incompatible. The team wants to boot the old server image against the existing data directory.

Tasks:

1. Explain why a simple binary rollback can fail or corrupt data.
2. Check vendor-approved downgrade paths and feature compatibility flags.
3. Identify which data and index formats already migrated.
4. Assess backup restoration and potential RPO loss.
5. Determine whether reverse CDC or blue-green cutover is needed.
6. Outline how to disable the plugin safely without corrupting state.
7. Validate business invariants and ACLs post-recovery.

## 88. Exercise 8: managed NoSQL and shared responsibility

Architecture:

```text
DynamoDB base table
DynamoDB Streams
Java SDK consumer
External search projection
Object storage backup export
```

Divide responsibilities:

- What does the provider handle on server binaries?
- Which components must the application team patch?
- How should IAM roles and conditions scope each worker?
- Who manages search extensions/plugins?
- If the event transformer develops a CVE, how do you contain exposure?
- Post-patch, how do you verify consumer idempotency and backlog catch-up?
- How are backup export permissions and redaction enforced?

## 89. Runbook: new security advisory for a driver or server

### Phase A — Scope assessment

1. Record advisory ID, source, publication timestamp, and affected versions.
2. Compare against actual runtime inventories: pods, nodes, Regions, and extensions.
3. Identify impacted apps, users, and datasets.
4. Review exploit prerequisites, required privileges, and network exposure.
5. Assess business impact and operational SLOs.
6. Classify as `AFFECTED`, `NOT_AFFECTED`, or `UNCERTAIN` backed by evidence.
7. Assign an incident/change owner.

### Phase B — Pre-patch mitigation

8. Check for vendor-recommended workarounds.
9. Safely disable affected unused features or modules per runbook.
10. Tighten network ACLs, roles, and audit monitoring.
11. Never enable unsafe TLS or auth fallbacks.
12. Monitor for suspicious queries or bulk exports.
13. Time-box temporary mitigations and exceptions.
14. Never stall a critical patch waiting for cosmetic dashboard updates.

### Phase C — Designing the change

15. Select the fixed version and verify artifact provenance.
16. Validate the JDK–driver–server–extension compatibility matrix.
17. Check mixed-version support and feature-compatibility constraints.
18. Verify backups, test restores, and RPO/RTO alignment.
19. Prepare canary, rolling, or blue-green steps matching vendor guidance.
20. Define clear stop, rollback, and recovery boundaries.
21. Run regression suites covering auth/TLS, CRUD, CAS, transactions, and CDC.
22. Run negative authorization and tenant-isolation tests.
23. Benchmark latency, throughput, and read freshness.

### Phase D — Execution

24. Deploy canary and verify actual live runtime versions.
25. Watch error rates, p99 latency, pool waits, and auth failures.
26. Watch replica health, quorum, and leader elections.
27. Monitor unknown write outcomes and idempotency reconciliation.
28. Monitor CDC checkpoints, lag, and downstream projections.
29. Expand rollout step by step per approved gates.
30. Halt immediately upon any cross-tenant leak, duplicate side effect, or corruption.
31. Keep unrelated new extensions off during the security fix.

### Phase E — Verification and closure

32. Capture a post-rollout fleet inventory.
33. Verify CVE applicability is genuinely resolved everywhere.
34. Confirm zero stale pods or unpatched nodes remain.
35. Verify audit trails and active auth/TLS policies.
36. Reconcile data consistency, CDC streams, and delete semantics.
37. Confirm backup/restore assumptions remain valid.
38. Document any lingering exceptions and follow-up actions.
39. Update runbooks and compatibility records.
40. Close only once both security and business-correctness gates pass with evidence.

## 90. Runbook: plugin or extension triggers an incident post-rollout

1. Isolate the offending extension, version, affected nodes/Regions, and workloads.
2. Inspect plugin load errors, command latency, and CPU/memory pressure.
3. Determine whether data corruption or privilege bypass occurred.
4. Throttle traffic or safely disable feature entry points where viable.
5. Never unload native modules recklessly if they own live storage types.
6. Check version, ABI, and config consistency across all nodes.
7. Audit logs for sensitive payload leaks or unexpected outbound egress.
8. Use feature kill switches strictly where they genuinely isolate the extension.
9. Assess state rollback, plugin data cleanup, and cluster compatibility.
10. Trigger restore/recovery workflows if safe in-place rollback is impossible.
11. Re-verify tenant isolation, auth policies, and business invariants.
12. Reconcile impacted CDC streams and derived projections.
13. Document root cause across code, privileges, dependencies, resources, or rollout sequencing.
14. Add targeted failover/fault-injection regression tests.
15. Keep the extension disabled until formal approval and verification pass.

## 91. Common misconceptions

**“Listing the new driver in the build file means production is patched.”** No; verify resolved classpath, packaged image, and live pods.

**“Scanning Java dependencies covers everything.”** Servers, JDKs, native modules, CDC connectors, and misconfigurations still carry risk.

**“Every HIGH CVE always precedes every MEDIUM CVE.”** Evaluate real exposure, exploit maturity, and blast radius.

**“No public IP means it cannot be exploited.”** Compromised workloads, SSRF, and lateral movement traverse private networks.

**“Unused features cannot hurt us.”** Loaded endpoints, parsers, or direct commands may still be reachable.

**“Once the vendor patched the server, the driver is safe automatically.”** False.

**“Managed databases mean zero security patching for us.”** Clients, SDKs, IAM, connectors, and integrations remain your responsibility.

**“Clean compilation proves driver compatibility with the server.”** It says nothing about TLS, transactions, failovers, CDC, or codec mappings.

**“Rolling upgrades guarantee zero downtime.”** Elections, reconnects, retries, and replica lag still occur.

**“One new node and two old nodes can coexist indefinitely.”** Mixed-version support is typically temporary.

**“Rollback always just means booting the old image.”** Storage and metadata compatibility can block downgrades.

**“Having a backup guarantees we can restore.”** Only tested restore drills verifying data integrity prove recoverability.

**“A patch triggered `Unauthorized`, so grant `dbAdmin`.”** Inspect the exact needed operation and apply least privilege.

**“Disabling TLS verification is a fine fix for upgrade compatibility.”** That silently guts transport security rather than solving trust properly.

**“Signed modules cannot have security bugs.”** Provenance confirms origin, not bug-free code or least privilege.

**“It's just a search plugin, so it can't compromise data security.”** It can expose restricted fields, alter query results, or exfiltrate data.

**“Turning off a feature flag removes the plugin's attack surface.”** Loaded code may still register handlers or accept direct commands.

**“Redis Lua scripts are atomic, so they can't cause outages.”** Expensive scripts stall event loops and spike latency.

**“UDFs run close to data, so they always beat Java.”** Resource contention, weak sandboxes, and security blast radius can make them far worse.

**“CDC connectors are read-only, so they're harmless.”** They read and can leak entire sensitive datasets downstream.

**“Kafka exactly-once means CDC patches can't duplicate records.”** Verify transaction boundaries and target-side idempotency.

**“Keeping raw tenant IDs out of logs makes tracing impossible.”** Correlation IDs, scoped tokens/hashes, and RBAC-protected logs work cleanly.

**“Vendor-supported plugins don't need permission tests.”** Always test effective permissions.

**“Lower p99 latency justifies approving an extension.”** You must also weigh privileges, compatibility, data integrity, rollback, and ownership.

**“If we can't patch today, close the finding.”** Apply mitigations, time-boxed risk acceptance, and active monitoring.

## 92. Practical deployment checklist

```text
[ ] Component inventory reflects live runtime pods and nodes.
[ ] SBOM includes direct, transitive, and native dependencies where applicable.
[ ] Driver, JDK, server, and support-lifecycle versions recorded.
[ ] Unapproved dynamic plugins blocked and audited.
[ ] Advisory applicability verified against trusted sources.
[ ] Risk triaged by exposure, privileges, and business criticality.
[ ] Fixed artifacts verified via hash, signature, and provenance.
[ ] Versions pinned/locked for reproducible builds.
[ ] Compatibility matrix covers JDK, driver, server, protocol, and auth.
[ ] Extension/plugin ABI and storage-format compatibility verified.
[ ] Mixed-version rolling sequence follows vendor support rules.
[ ] Feature-compatibility and downgrade limits understood.
[ ] Backups and restore drills rehearsed under realistic scopes.
[ ] Security patches separated from optional feature rollouts where viable.
[ ] TLS, hostname checks, and least privilege preserved intact.
[ ] Driver retries, CAS, and transaction semantics verified.
[ ] Unknown write outcomes reconciled cleanly without double effects.
[ ] Read-your-writes and replica consistency contracts preserved.
[ ] CDC checkpoints, resume, gaps, and deduplication tested.
[ ] Deletes and tombstones never resurrect during replays.
[ ] Plugins restricted strictly to needed roles, files, and networks.
[ ] Server-side scripts and UDFs bounded by resource budgets.
[ ] No module command or script privilege escalations exist.
[ ] Extension ownership and ongoing patching cadence assigned.
[ ] Canary stop conditions and maintenance windows defined.
[ ] Telemetry covers p95/p99, auth failures, retries, and lag.
[ ] Query plans, index storage, and write amplification monitored.
[ ] Live versions verified across every production pod and node.
[ ] Unsupported/EOL components carry active remediation plans.
[ ] Exceptions are time-boxed with compensating controls.
[ ] Profilers and debug logs emit zero credentials or PII.
[ ] Rollback and recovery procedures genuinely tested.
[ ] Post-change data correctness and security audits completed.
```

## Conclusion

**Patching drivers and servers and evaluating extension impact** are security disciplines bound directly to NoSQL correctness and operational resilience. Outdated versions leave exploitable flaws open, while unverified upgrades or plugins can break authentication, transactions, replication, CDC streams, stored formats, and recoverability. Manage **security risk** and **change risk** side by side rather than chasing version numbers blindly.

A dependable workflow begins with **accurate runtime inventories and SBOMs**, validates advisories against real sources, prioritizes by actual exposure and business criticality, picks proven compatible combinations across **JDK, driver, server, protocol, features, and extensions**, and rolls out through vendor-supported canary, rolling, or blue-green paths. Comprehensive verification spans **AuthN/AuthZ, TLS, read/write semantics, CAS/idempotency, failovers, CDC checkpoints, data integrity, p95/p99, backups/restores, and rollback boundaries**.

Treat every extension—Redis modules and Lua scripts, MongoDB server-side features and integrations, Cassandra/ScyllaDB UDFs and custom auth providers, search/graph plugins, and CDC converters—as **code crossing its own trust boundary**. Audit provenance, dependencies, privileges, data/network access, resource limits, compatibility, and safe removal. A plugin that shaves query latency is never worth deploying if it opens unguarded data paths, crashes the database, or traps backups behind an unreadable format.

The ultimate goal is **shrinking the attack surface without sacrificing availability, data correctness, or recoverability**: patches must reach every live runtime process, extensions must stay gated behind concrete evidence, and every residual risk must carry an explicit owner, boundary, and remediation plan.
