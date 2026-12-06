# Avoiding Direct File Edits or Installing Extra Dependencies on Live Instances

When an application is serving users, any modification to source files, executables, or dependencies can alter the behavior of the running version. Editing a file directly on a server, copying a fresh build over the current directory, or running dependency installation commands directly on production may appear to be a fast fix, yet the result rarely matches the tested artifact. A server ends up running a state the development team cannot reproduce, test, or roll back accurately.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson places artifact management squarely in the deployment lifecycle: produce an identifiable, tested, and stored release package; deliver that package to the target environment via a controlled workflow; and replace versions through a new deployment. When bugs emerge, teams fix source code or configuration inside the development workflow, produce a new artifact, and release it. Live serving instances should never become a place for editing source code or installing dependencies.

## 1. Live Instances Must Maintain a Reproducible State

A production application is more than a folder of source code. Its true runtime state comprises multiple parts:

- **Artifact:** compiled code package, application package, container image, or VM image created from a build.
- **Runtime:** process, container, function instance, or host executing the artifact.
- **Configuration:** environment variables, launch parameters, feature flags, connection settings, and resource limits.
- **Data:** business data, user files, processing state, and records that must persist across deployments.
- **Platform dependencies:** runtime, OS, system libraries, network services, and components the artifact requires to operate.

In controlled deployments, these parts are managed traceably. The artifact has an explicit version or digest; configuration is supplied per environment; persistent data lives in appropriate storage services; runtime instances are instantiated from the declared artifact and configuration.

If an engineer edits a file directly on a live server, runtime state diverges from the original artifact. If extra dependencies are installed via a package manager on that machine, the actual library list also diverges from lockfiles and manifests. From that moment onward, dashboards may display the old version label while the executing content has changed.

This is **configuration drift** or **runtime drift**: the live environment diverges from the state described in source control, artifacts, and deployment configuration. Drift makes troubleshooting, scaling out instances, and rolling back unreliable.

## 2. Why Not Edit Files or Install Dependencies on Production?

### Instance State Diverges Across Nodes

An application often runs across multiple servers, containers, or instances. Patching only one instance leaves subsequent requests handled by another instance still running old code. Users experience inconsistent behavior: the exact same action succeeds at times and fails at others; one node serves new UI while the API executes old logic.

When the platform auto-replaces unhealthy instances or scales up capacity, manual changes are usually not copied to new instances. The manual fix vanishes as soon as the instance is replaced.

### Tested Artifact No Longer Matches Running Artifact

CI tested a specific commit and set of dependencies. Swapping files or installing libraries post-release creates an untested combination. Test results from the original artifact can no longer certify that the modified state remains safe.

### Difficult Rollback and Incident Reproduction

Rollback typically relies on redeploying the previous version's artifact. If production holds manual edits, redeploying wipes those edits, while preserving them leaves nobody certain what to keep. When failures happen, the team struggles to reproduce the state to isolate root causes.

### Risk of Disrupting Active Requests

Overwriting libraries or executables while processes are using them can cause inconsistent behavior. Some files are already loaded in memory while others are read on demand; existing workers may execute old code while newly spawned workers load new code. Changing dependencies can also break ABIs, runtime versions, or native libraries needed by running processes.

### Security and Software Supply Chain Risks

Installing packages directly on production can pull the wrong version, fetch from unapproved sources, or bypass vulnerability checks. A new dependency can pull in unintended transitive dependencies as well. Without saved manifests, lockfiles, checksums, and download origins, teams struggle to prove which components entered the runtime environment.

### Lack of Complete Change History

Editing a file over SSH or running manual commands inside a container leaves no commit, pull request, build record, or deployment record. The next on-call engineer does not know when the change happened, by whom, why, or how to undo it.

## 3. Distinguishing Artifacts, Configuration, and Data

To avoid patching live instances directly, first clarify which layer each type of change belongs to.

| Component | Examples | Management approach |
|---|---|---|
| Source code and dependencies | Source code, packages, libraries, binaries | Change in repository; rebuild and retest |
| Artifact | JAR, ZIP, executable, container image, VM image | Create immutable version, store in artifact registry |
| Environment configuration | Endpoints, timeouts, feature flags, worker counts | Manage via deployment config or controlled config systems |
| Secrets | Passwords, tokens, private keys | Secret manager or secure credential injection |
| Business data | Orders, accounts, payment states | Databases or durable data services |
| User-generated files | Images, documents, uploads | Object storage or separately managed persistent volumes |
| Ephemeral data | Local caches, intermediate files, scratch space | Temp directories or storage safe to wipe and recreate |

Treat artifacts as immutable release inputs. To change code or dependencies, build a new artifact. To change configuration, update declared configuration and deploy it through controlled pipelines. To change data, use migrations or corresponding operational workflows. Never edit files inside the application directory as a substitute for these workflows.

Not every writable file needs preservation. Some platforms provide temporary directories or ephemeral filesystems for runtime scratch work. Caches or intermediate files can live there if designed accordingly, yet never treat ephemeral storage as the sole home for business data. When instances rotate, ephemeral data disappears.

## 4. Proper Workflow for Changing Source Code or Dependencies

When fixing bugs or upgrading libraries, follow a verifiable chain:

1. Create a change branch or commit in the repository.
2. Update source code, manifests, and lockfiles in the development environment.
3. Run unit tests, integration tests, compatibility checks, and dependency security checks.
4. Build the artifact from the designated commit.
5. Attach version or digest; store build metadata and verification results.
6. Push the artifact to an access-controlled registry.
7. Deploy the artifact to a testing or staging environment.
8. Verify behavior with smoke tests, integration checks, and relevant metrics.
9. Release that exact tested artifact to production using an appropriate rollout strategy.
10. Monitor outcomes; if errors occur, halt rollout or revert to the previous stable artifact.

This flow guarantees production receives the exact tested package. Even for urgent hotfixes, create a committed change, run minimum checks proportionate to urgency, build a new artifact, and release via deployment automation. Afterward, backfill any skipped tests and update incident documentation.

~~~mermaid
flowchart TD
    A[Bug fix or dependency update needed] --> B[Update repository and lockfile]
    B --> C[Review and test]
    C --> D[Build new artifact]
    D --> E[Assign version or digest]
    E --> F[Store artifact in registry]
    F --> G[Deploy staging]
    G --> H[Smoke test and verify]
    H --> I{Meets release criteria?}
    I -- No --> B
    I -- Yes --> J[Deploy production]
    J --> K[Monitor health and traffic]
    K --> L{Critical errors?}
    L -- Yes --> M[Rollback or halt rollout]
    L -- No --> N[Confirm serving version]
~~~

## 5. Packaging Dependencies Before Release

Dependencies must be declared in manifests and locked using lockfiles or equivalent mechanisms. Build pipelines must install the exact locked dependency set, verify runtime compatibility, and package them as required by the platform.

For example, in a Python application, a dependency file pins explicit versions:

~~~text
requests==2.32.3
pydantic==2.9.2
~~~

Pipelines install dependencies inside a controlled build environment, run tests, and package the app. To upgrade a library, the team updates manifests/lockfiles via a reviewed change and builds a new artifact.

Never run commands like this on production hosts:

~~~bash
pip install requests --upgrade
~~~

That command pulls whatever latest version satisfies constraints at that moment, offering no guarantee it matches what the build environment tested. It can also alter transitive dependencies or conflict with packages used by other applications on the same host.

With containers, dependencies are typically installed during image build. Example:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --requirement requirements.txt

COPY src/ ./src/

CMD ["python", "-m", "src.main"]
~~~

The image is built and assigned a tag or digest in the pipeline. When packages need upgrading, update requirements, build a new image, test, and deploy that image. Running containers never need to be opened to install extra packages.

For Java, .NET, Node.js, or other runtimes, the principle holds: dependencies are declared and locked in the corresponding build system; complete artifacts are produced prior to release. Never treat a manually installed dependency folder on one instance as the source of truth for remaining instances.

## 6. Using Immutable Artifacts and Accurately Identifying Versions

An immutable artifact is one whose content is never edited in place once created and released. When changes occur, the pipeline builds a new artifact with a new identifier. This lets every environment reference the exact tested content.

Artifact identifiers can include:

- Release version such as **2.4.1**.
- Commit SHA or build ID.
- Container image digest.
- Package file checksum.
- Metadata linking version, source revision, and build output.

Tags can help humans, yet if tags allow overwriting they do not guarantee immutable content. With container registries, use digests to pinpoint exact images. With application packages, store checksums and verify checksums prior to deployment.

A release record should answer:

- Which artifact is running?
- Which commit built that artifact?
- Which dependencies and runtime were used?
- Which tests did the build pass?
- Who or which pipeline approved the release?
- To which environment and when was the artifact deployed?
- Where is the prior version available for redeployment?

Consequently, when scaling out instances, replacing hosts, or recovering from incidents, the platform recreates runtimes from the exact artifact rather than depending on a manually tweaked machine.

## 7. Configuration and Secrets Must Not Be Hardcoded into Artifacts

Using one artifact across multiple environments requires separating environment configuration from executable code. For example, staging payment service URLs differ from production; queue names, concurrency limits, or feature flag states also differ.

Configuration can be supplied via environment variables, deployment parameters, ConfigMaps, or dedicated configuration management systems. Configuration requires reviews, version history, and controlled deployment. A configuration change can alter application behavior just like code changes, so traceability and rollback capability are essential.

Secrets like passwords, API tokens, and private keys should live in secret managers. Runtimes obtain access to required secrets based on workload identity. Never embed secrets in images, commits, public config files, or manual commands saved in shell history.

Separating configuration from artifacts does not authorize ad-hoc edits directly on production. Config changes must still flow through sources of truth and controlled deployment mechanisms to avoid drift across instances.

## 8. Separating Persistent Data from the Application Version Filesystem

A frequent reason engineers edit files directly on production is that applications write user uploads, reports, or state inside the installation directory. That layout risks wiping data during artifact replacement or stranding data on a single instance.

Classify files by lifecycle:

- **Application files:** source code, libraries, default templates, and static assets bundled in the artifact. When changed, build a new artifact.
- **Temporary files:** downloaded files for processing, caches, or regenerable intermediates. Store in bounded temporary areas with cleanup policies.
- **Business files:** user images, documents, exports, or retained data. Store in object storage, databases, or separately managed persistent volumes.
- **Configuration files:** environment values and operational parameters. Manage through configuration systems.

In containers, the container filesystem is typically treated as replaceable. Never write unique persistent data into a container's writable layer. On VMs or bare-metal hosts, application directories should likewise be treated as deployment-managed content; persistent data must live on independent volumes or data services.

When swapping versions, new runtimes attach to persistent data as declared. This enables replacing instances without losing data and allows multiple instances to access a consistent data source.

## 9. Data Schema and Dependency Changes Can Affect Rollback

Creating a new artifact swaps application code, yet does not automatically solve data compatibility. A new version may add database columns, alter message formats, or write files under a new schema. If code rolls back to an old version, the old version must still read data written by the new version.

A common database strategy is **expand-and-contract**:

1. Expand the schema backward-compatibly with old versions, e.g., add new columns with defaults or nullable constraints.
2. Deploy the new application capable of working with both old and new structures.
3. Backfill/migrate data gradually and verify outcomes.
4. Only after no older version relies on the old structure, remove obsolete columns or tables.

For messages or files, version schemas and maintain read compatibility during transitions. For dependencies, check API changes, data formats, and protocols exchanged with backing services.

Do not bundle destructive migrations into a release without a recovery path. When migrations cannot roll back cleanly, prepare backups, test restores, forward-fix plans, or compensating actions evaluated upfront.

## 10. Deploying New Versions Without Editing Running Instances

Several strategies replace versions without directly modifying content on serving instances:

| Strategy | Execution | Characteristics |
|---|---|---|
| Rolling update | Provisions new instances in batches and gradually replaces old ones | Preserves partial serving capacity throughout updates |
| Blue-green | Stands up a parallel environment, verifies, then switches traffic | Enables fast switch back to old environment if kept ready |
| Canary | Shifts a small traffic percentage to the new version, monitors, then expands | Limits blast radius if errors appear |
| Recreate | Stops the old version and starts the new version | Simple, though causes downtime without redundancy |

Regardless of strategy, releases must reference built artifacts. Deployment orchestrators provision new runtimes, run health checks, and adjust routing. When rollout fails criteria, halt traffic shifting and redeploy the stable artifact.

~~~mermaid
flowchart LR
    Old[Stable version] --> LB[Traffic router]
    New[Newly deployed artifact] --> Check[Health check]
    Check -->|Pass| LB
    Check -->|Fail| Stop[Halt rollout]
    LB --> Users[Users]
    Stop --> Old
~~~

Not every application supports zero-downtime traffic shifting. Account for startup times, readiness probes, draining active connections, in-flight jobs, and data compatibility. Single-instance deployments may incur brief downtime when swapping versions. Deployment plans must reflect real system capabilities.

## 11. When Emergency Action Is Needed in Production

Situations arise demanding emergency action to restore service, such as toggling off a broken feature, blocking an endpoint, or temporarily tuning a parameter. Mitigation actions must be distinguished from editing artifact content in place.

When supported by platforms, favor controlled, auditable mechanisms like feature flags, versioned runtime configs, traffic switches, or rollbacks. These adjustments still require an owner, timestamp, rationale, impact scope, and review deadline.

When direct access is unavoidable for emergency mitigation:

1. Verify authorization and log incident justification.
2. Capture current version info, logs, and state before making changes.
3. Keep edits to the minimum scope; avoid installing packages or overwriting libraries actively used by running processes.
4. Record exact commands, files, and altered values for reconciliation.
5. Monitor service health immediately afterward.
6. Codify temporary mitigations into reviewed commits/configs inside repositories or authoritative config sources.
7. Build tested artifacts or configs and redeploy via pipeline.
8. Verify runtimes returned to managed states; clear drift and close the mitigation record.

Emergency actions are controlled recovery measures. They must never become routine release habits or excuses for leaving unreproducible versions running.

## 12. Detecting and Remediating Runtime Drift

To know whether production differs from released artifacts, periodically reconcile actual state against desired state.

Approaches include:

- Recording artifact digests or checksums at deployment and exposing them in workload metadata.
- Periodically checking image versions, package manifests, or binary checksums in monitored environments.
- Managing infrastructure and configuration with Infrastructure as Code.
- Restricting write permissions to application installation directories.
- Auditing shell access, package changes, and resource edits.
- Using policies or admission controls to block unapproved images.
- Alerting when runtime versions diverge from release records.
- Replacing drifted instances with fresh instances from standard artifacts after evaluating in-flight data and state.

Not every filesystem change indicates alarming drift: logs, caches, and temp files appear during execution. Define clearly which paths belong to artifacts versus data or ephemeral areas. Reconciliation should focus on executable components and managed configs.

## 13. Practical Example: Upgrading a Vulnerable Library

Suppose production runs library version 1.8 and security discovers a vulnerability. An engineer might think of SSHing onto the server and running a package manager to install 1.9. That creates unmanageable state: one instance changes while others remain on 1.8, lockfiles miss 1.9, and pipelines lack any matching tested artifact.

A sound workflow proceeds as follows:

1. Create a change on a security branch, updating manifests and lockfiles to the evaluated version.
2. Check advisories, changelogs, and API compatibility for the dependency.
3. Run unit tests, integration tests, and dependency scans.
4. Build a new artifact binding commit SHA and digest.
5. Store the artifact in the registry and create a release record.
6. Deploy to staging and verify features exercising the library.
7. Release via canary or rolling update depending on system capabilities.
8. Monitor error rates, latency, and relevant business flows.
9. If criteria pass, complete rollout; if errors emerge, revert to the previous stable artifact and investigate.
10. Confirm all serving instances reference the new approved artifact.

As a result, the dependency updates uniformly with history, reproducibility, and a rollback path. The team also retains evidence that the production artifact cleared all required checks.

## 14. Pre- and Post-Release Checklists

Before releasing:

- [ ] Source code and dependencies are modified in version-controlled repositories.
- [ ] Manifests and lockfiles accurately reflect required dependencies.
- [ ] Artifact is built in a pipeline with version, digest, or checksum.
- [ ] Testing and security scans ran on the artifact to be released.
- [ ] Artifact is stored in a registry and redeployable.
- [ ] Environment configs and secrets are managed separately under control.
- [ ] Persistent data does not depend on application installation directories.
- [ ] Migrations and schemas remain compatible with rollback plans.
- [ ] Rollout strategy, health checks, and stop criteria are defined.

After releasing:

- [ ] Production runs the exact approved version/digest.
- [ ] Zero out-of-band code edits or dependency installs occurred outside pipelines.
- [ ] All instances received the expected version.
- [ ] Smoke tests and business checks pass.
- [ ] Logs, metrics, traces, and alerts are operational.
- [ ] No runtime drift detected outside permitted ephemeral write areas.
- [ ] Previous artifact remains ready for rollback under retention policies.
- [ ] Release record documents timestamp, approver, artifact, and verification outcomes.

## Conclusion

Avoiding direct edits to executables and avoiding installing extra dependencies on live instances keeps production aligned with tested artifacts. Whenever code or libraries must change, update repositories, lock dependencies, build new artifacts, test, and release via pipelines. Configuration, secrets, and persistent data must follow separate lifecycles. If emergency mitigations occur, document thoroughly and restore changes into authoritative sources. In doing so, every version remains identifiable, reproducible, scalable, and safely reversible.
