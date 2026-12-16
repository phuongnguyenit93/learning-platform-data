# Preparing Environments for Offline or Network-Restricted Execution

A test batch may need to run in an environment without Internet access, a restricted internal network, unstable connectivity, or access limited to a few approved services. These conditions are common in enterprise networks, isolated labs, segregated systems, CI runners inside private networks, or environments enforcing strict outbound data controls.

In such cases, environment preparation must happen before tests start. The team must know which components need downloading or syncing, which versions are permitted, how to verify artifact integrity and provenance, which dependent services can run internally, what data must be prepared, and which constraints affect test scope. The goal is building an environment that is **complete, consistent, reproducible, and backed by traceable evidence**, even when fetching dependencies or calling external services at runtime is impossible.

## 1. Distinguishing Offline from Network-Restricted Environments

These two scenarios are related but not identical. Determine the exact connectivity level before designing preparation steps.

| Scenario | Characteristics | Typical Preparation Approach |
| --- | --- | --- |
| Completely offline | Test machine or network has no path to the Internet or external networks | Pre-stage all artifacts, packages, images, data, and docs; transfer via controlled channels |
| Air-gapped | Physically or logically isolated from other networks per security policy | Controlled import/export workflows, staging zones, artifact inspection, and approval |
| Restricted internal network | Access limited to allowlisted registries, mirrors, repositories, or endpoints | Configure proxies, DNS, firewalls, and internal mirrors |
| Unstable connectivity | Network is reachable without guaranteed stability or bandwidth | Caching, bounded retries, pre-fetching, and resilience checks |
| One-way transfer only | Can receive artifacts from a staging zone without sending data back out | Prepare input bundles and export reports per approved transfer procedures |

Do not assume "offline" simply means the Internet is blocked. An environment may still reach internal DNS, package mirrors, or registries. Conversely, a proxied network might still block certain endpoints or protocols. List genuinely required connections and confirm with network administrators before choosing a solution.

## 2. Cataloging All Dependencies Before Disconnecting

The most important step is identifying everything tests require prior to entering a restricted network. A single missing dependency can halt an entire suite midway or produce hard-to-diagnose `BLOCKED` outcomes.

The catalog should cover:

- **Application source and artifacts:** repository snapshots, packages, binaries, images, build outputs, and required submodules.
- **Development dependencies:** runtime libraries, package managers, compilers, SDKs, build plugins, test frameworks, and browser drivers.
- **Containers and OS:** base images, service images, OS packages, runtime images, and support tool images.
- **Data and schemas:** migrations, seeds, fixtures, sample files, schema registry exports, and synthetic test datasets.
- **Dependent services:** databases, caches, message brokers, identity providers, mail servers, object storage, simulators, and stubs.
- **Operational tooling:** test runners, report converters, log collectors, trace collectors, CLIs, and provisioning scripts.
- **Trust material:** CA certificates, internal certificates, public keys, checksums, digital signatures, and artifact provenance metadata.
- **Documentation:** setup guides, configurations, runbooks, execution commands, recovery procedures, and compatibility matrices.

Each dependency must specify name, version, source, checksum or digest, owner, and ingestion method. Mark mandatory versus optional dependencies so impact can be assessed if a component is unavailable.

Example inventory table:

| Dependency | Version | Canonical Source | Evidence to Store | Mandatory? |
| --- | --- | --- | --- | --- |
| Application runtime | Project-locked version | Internal artifact repository | Package digest and release source | Yes |
| Test libraries | Per lockfile | Internal package mirror | Lockfile and checksums | Yes |
| PostgreSQL image | Approved tag and digest | Internal container registry | Image digest and signature if any | Yes |
| Browser/driver | Compatible version pair | Internal tools repository | Version manifest and checksum | Suite-dependent |
| Payment simulator | Contract-aligned version | Internal artifact repository | Digest, config, and test data profile | Suite-dependent |

Never use mutable tags like `latest` as the sole identifier for a dependency. Lock exact versions and, for container images, record digests to identify the exact image executed.

## 3. Preparing Dependencies via Internal Caches and Mirrors

If the network permits reaching internal systems, the most convenient approach is maintaining internal package mirrors, artifact repositories, or container registries. Runners fetch dependencies internally rather than hitting the Internet on every run.

### Package Managers and Dependency Caches

Each language or tool manages dependency caching differently. Configure internal package sources, lock versions, and ensure caches contain all required transitive dependencies.

General setup flow:

```text
Project lockfile
      |
      v
Internal package mirror
      |
      v
Runner cache / local package store
      |
      v
Build and test without external network
```

A cache is only a performance copy, not the source of truth for dependencies. The approved lockfile or manifest dictates required versions. On a cache miss, an offline runner must fail reporting the missing dependency instead of silently picking the closest match.

### Internal Container Registries

If tests use Docker or containers, synchronize all needed images, including base images and service images. Record digests, architectures/platforms, and image origins. Verify images exist on runners before cutting network access; do not inspect only the primary image while overlooking database, broker, browser, or simulator images.

### When No Mirror Is Available

Create an offline dependency bundle on a machine or zone with access, then transfer it to the target environment via approved channels. Bundles must include manifests, checksums, and installation instructions. For package managers supporting offline mode, verify beforehand that the cache or bundle contains all transitive dependencies and required plugins.

Never manually download dependencies onto test runners without leaving audit trails. That makes runs non-reproducible and obscures where packages originated.

## 4. Creating Offline Artifact Transfer Bundles

In air-gapped environments, artifacts typically pass through a staging zone. Transfer bundles need clear structure and manifests so recipients can verify contents prior to installation.

Example bundle:

```text
offline-test-bundle/
  manifest.yml
  checksums.txt
  signatures/
  application/
  packages/
  container-images/
  test-tools/
  database/
    migrations/
    seed/
  fixtures/
  configuration-templates/
  documentation/
```

The manifest should record:

- Bundle ID and creation date.
- Commit or release under test.
- Name, version, source, and digest of every artifact.
- Compatible platforms or CPU architectures.
- List of mandatory and optional dependencies.
- Schema, migration, and fixture versions.
- Creator, approver, and verification status.
- Installation, verification, and removal instructions.

Bundles must be built from traceable sources. After packaging, compute checksums or digests and sign the manifest if required by organizational policy. On the receiving side, verify signatures and checksums before extracting or installing. If checksums mismatch, signatures fail, or manifest provenance is unclear, halt the process and escalate per artifact governance policy.

Checksums detect unintended alterations during storage or transit. Digital signatures verify release origin and authenticity using trusted keys. Both serve distinct purposes and should be applied per organizational requirements.

## 5. Locking Versions and Ensuring Reproducibility

Offline environments break easily when a package disappears from cache, an image tag mutates, or a build tool tries auto-downloading a new plugin. Therefore, every dependency affecting outcomes must be locked and recorded.

Common safeguards:

- Commit lockfiles and verify lockfiles do not mutate during pipeline runs.
- Lock runtime, compiler, SDK, test framework, and build plugin versions.
- Reference container images by digest rather than tag alone.
- Store dependency manifests alongside build or release artifacts.
- Point package manager configurations strictly to approved internal sources.
- Disable automatic dependency updates on runs requiring reproducibility.
- Record OS package and system tool versions if they influence tests.
- Store provisioning scripts and script versions.

For example, a test run should record `commit`, runner image digest, runtime version, lockfile hash, and database image version. When a subsequent run fails, the team can compare these values to see what changed in the environment.

## 6. Preparing Data and Databases Without External Connections

Data must be prepared ahead of time or generated from fixtures embedded in the environment. Ensure sufficient data exists to execute tests without carrying unnecessary production data.

### Databases and Migrations

- Package exact-version schemas and migrations.
- Verify migration ordering and applicability on empty databases or defined snapshots.
- Prepare idempotent seeds or explicit reset procedures.
- Specify required encoding, collation, timezone, extensions, and database settings.
- Record database server version and image digest.
- Test backup/restore if suites require initializing large datasets.

### Test Data and Fixtures

Fixtures should use synthetic data with stable IDs and version numbers. If tests require realistic sensitive cases, use only data processed under approved policies. Never embed real tokens, passwords, or personal data in offline bundles.

For parallel runs, create separate namespaces, tenants, or databases per run ID. When sharing a snapshot, clearly govern which tests read, which write, and how state is restored.

### Controlled Data Synchronization

When importing data from another zone, manifests must record origin, creation timestamp, schema version, anonymization workflow, and checksums. After import, verify record counts, referential integrity, and key business invariants before running the suite.

## 7. Replacing External Services with Simulators, Stubs, or Sandboxes

An offline environment cannot call external providers directly. Depending on objectives, teams can use fakes, stubs, simulators, or pre-staged internal sandboxes.

| Replacement | Appropriate When | Limitations |
| --- | --- | --- |
| Fake | Simple in-code behavior simulation suffices | Does not verify real protocols or implementations |
| Stub server | Fixed or scripted responses suffice | Does not simulate full external state or error modes |
| Simulator | Multi-state flows, callbacks, timeouts, or events are needed | Accurate only within implemented scenarios |
| Synchronized internal sandbox | Testing closer to provider contracts is required | May lack latest data, settings, or updates |

For instance, payment tests can use a payment simulator to generate success, failure, timeout, and duplicate callbacks. Simulators must match the response formats and schemas expected by the application. Contract tests can verify request/response mappings against approved contracts or specifications.

Passing simulator tests proves the application handles modeled scenarios correctly. It does not prove Internet connectivity, TLS validation, quotas, or real provider service health. Those checks must occur in an appropriately connected environment, typically integration or staging.

## 8. Preparing Internal Network, Proxy, and Certificate Configuration

In restricted networks retaining selective connectivity, compile the exact list of required endpoints, ports, and protocols in coordination with network and security administrators.

Key elements to verify:

- Internal DNS resolves hostnames for package mirrors, registries, and services accurately.
- Proxies are configured per tool; proxy variables are not dropped inside containers or subprocesses.
- Allowlists contain only needed endpoints and ports without arbitrary widening.
- Internal CA certificates are installed in trust stores for the OS, runtime, package managers, and containers.
- System clocks are synchronized so TLS, tokens, and timestamps work reliably.
- Routing between runners and databases, brokers, and artifact repositories is verified.
- Secret references and service identities hold least-privilege permissions.

Never disable TLS verification or bypass certificate checks just to make package downloads succeed. If certificate errors occur, identify the proper CA, chain, hostname, and trust store to configure. Similarly, avoid putting proxy passwords or tokens into command-line flags, logs, or shareable manifests.

## 9. Preparing Offline CI Runners

Offline runners must fetch source, build, run tests, and archive reports without calling external endpoints at runtime. Prepare runners either via pre-baked runner images or provisioning from verified bundles.

Typical preparation workflow:

1. Choose the runner image and platform matching project requirements.
2. Install runtimes, compilers, package managers, test frameworks, and reporting tools from internal sources or bundles.
3. Sync dependencies against lockfiles and verify cache completeness.
4. Load required database, broker, browser, and simulator container images.
5. Configure DNS, proxies, certificates, and internal access rights.
6. Stage fixtures, seeds, schemas, and test data.
7. Run a preflight job confirming all dependencies resolve without external network access.
8. Execute a small smoke suite, store reports, and compare results against baseline.

Runners should have fixed versions or image digests. When updating a runner, build a new version and pass equivalent verification before replacing the active runner.

### Avoiding Hidden Network Dependencies

Some tools lazily download browsers, plugins, schemas, or binaries on first launch. Identify those behaviors during preparation and pre-fetch corresponding artifacts. Run preflight checks under genuine network restriction to expose missing dependencies rather than testing on Internet-connected machines.

## 10. Designing Tests for Network Constraints

Not every test can run completely offline. Classify tests by network dependency and clarify what conclusions are valid.

| Test Category | Runnable Offline? | Conditions or Limitations |
| --- | --- | --- |
| Unit tests | Usually yes | Dependencies installed or replaced by test doubles |
| Component tests | Yes | Component and local dependencies ready |
| Contract tests | Yes | Contracts/schemas stored locally at matching versions |
| Internal integration tests | Yes | All required services, databases, and brokers run inside internal network |
| External provider integration | Limited | Uses simulators or sandbox mirrors; does not prove live connectivity |
| TLS/DNS/Internet connectivity tests | Cannot verify fully when paths are blocked | Requires an environment with approved connectivity |
| Real email/SMS or webhook tests | Limited | Uses mail sinks, simulators, or internal endpoints |
| Performance tests | Possible within environment limits | Results depend on resources and do not represent production load if topology differs |

If a test needs an external service without an equivalent simulator, mark it `BLOCKED` or `NOT RUN` per policy with explicit rationale and target environment. Never automatically mark `PASS` simply because the rest of the suite succeeded.

## 11. Storing Evidence and Maintaining Traceability

Offline environments demand thorough evidence archiving since online lookups or artifact re-downloads may be impossible post-run. Reports must capture enough context for anyone to reproduce or investigate.

Information to save:

- Run ID, job ID, start/end timestamps, and triggering user or pipeline.
- Commit, build ID, artifact digest, and bundle ID.
- Runner, OS, runtime, test framework versions, and package lockfile hash.
- Container image, database schema, migration, and fixture versions.
- Relevant network settings like proxy profile, registry/mirror, and certificate bundle version; no secrets.
- List of used dependencies and checksums/digests.
- Executed, skipped, blocked, or not-run tests with reasons.
- Logs, test reports, internal traces, and artifact integrity verification outcomes.

If reports cannot leave the network, store artifacts internally under appropriate retention policies. If an export workflow exists, export only permitted data and inspect contents before transfer.

## 12. Troubleshooting Common Failures

| Symptom | Possible Cause | Investigation and Resolution |
| --- | --- | --- |
| Build reports missing package | Cache or bundle lacks transitive dependencies | Cross-check lockfile against manifest, add exact versions, verify checksums |
| Container fails to start | Image missing, wrong architecture, or missing dependency image | Check digest, platform, and bundle image inventory |
| Package manager still tries reaching Internet | Repo URL or plugin not pointed to mirror/offline cache | Inspect tool config and re-test under strict network restriction |
| TLS error reaching mirror | Incorrect CA chain or trust store | Verify hostname, certificate chain, and install approved CA |
| Test times out calling service | Internal DNS, routing, port, or dependency unready | Check internal connectivity, health checks, and service logs |
| Test fails due to data differing from baseline | Seed/schema/fixture out of sync | Verify data versions, migrations, and reset steps |
| Simulator returns mismatched response | Simulator drifted from contract or scenario | Cross-check schemas, contract versions, and test fixtures |
| Unable to reproduce prior run | Missing bundle ID, digest, config, or report | Complete manifests and capture full run context |

On unstable connections, bounded retries help absorb transient transport glitches. Always preserve initial attempt records and never let retries hide missing dependencies or invalid package sources. When completely offline, never configure retries for endpoints guaranteed unreachable; catch missing dependencies in preflight instead.

## 13. Example: Setting Up Payment Testing in an Air-Gapped Network

Suppose a team must run regression for a Payment service inside an Internet-free lab. Tests need the app runtime, test libraries, PostgreSQL, a message broker, a payment simulator, and order fixtures.

The team proceeds as follows:

1. Create a manifest listing commit, runtime, packages, database/broker images, simulator, schema, and fixture versions.
2. Gather artifacts from approved internal sources, assemble the bundle, compute checksums, and sign the manifest per policy.
3. Transfer the bundle via the authorized staging zone; recipients verify signature, checksums, and manifest contents.
4. Load images into the lab's internal registry or container runtime; install packages from prepared caches.
5. Initialize the database from migrations and seeds; start the broker and payment simulator.
6. Run preflight to verify service health, schema, event topics, simulator endpoints, and initial data.
7. Run unit, component, contract, and integration tests inside the lab network; save reports, logs, and internal traces.
8. Compare against baseline, mark tests blocked due to lack of live provider connectivity, and store bundle ID and artifact digests.

In this scenario, the team can conclude callback handling logic and internal interactions across the Payment service, database, and broker passed for executed tests. The team cannot yet claim live TLS connectivity or real external payment provider behavior is verified when the simulator is the sole dependency. That verification requires a dedicated pass in an approved connected environment.

## 14. Pre-Offline Execution Checklist

Before starting, the operator should confirm:

- [ ] Identified network restriction type: offline, air-gapped, allowlist, or unstable connectivity.
- [ ] Inventoried source, packages, tools, images, data, and dependent services.
- [ ] Dependency versions locked and recorded in a manifest.
- [ ] Package caches, mirrors, or bundles include transitive dependencies.
- [ ] Container images match required digests and platforms.
- [ ] Artifact checksums/signatures verified per policy.
- [ ] Runtime, certificates, DNS, proxies, and internal routing are ready.
- [ ] Database schemas, migrations, seeds, and fixtures are prepared.
- [ ] Simulators/stubs align with contracts and have documented limitations.
- [ ] Runner builds and executes tests under genuine network restriction.
- [ ] Tests unable to run offline are classified with clear reasons.
- [ ] Reports store bundle ID, run context, dependency digests, and evidence.
- [ ] Procedures exist to update bundles, retire stale artifacts, and restore environments.

Successful offline or restricted-network preparation begins with knowing exactly what tests require and controlling every dependency's provenance. When packages, images, data, configurations, and evidence are versioned, verified before use, and saved alongside the run ID, teams can still run reproducible, traceable tests. Explicitly documenting simulator limits and unrunnable tests also keeps reports honest about verified scope.
