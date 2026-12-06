# Using Immutable Images Instead of Untraceable Manual Edits

## 1. Why Use Immutable Images?

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice shifting traffic, health checking, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud. For virtual machines and servers, a critical part of deployment strategy is ensuring every machine is created from an image with defined provenance, content, and version.

Manual operations often begin by creating a VM and logging in via SSH/RDP to install packages, edit configuration files, replace binaries, open ports, or tweak services. Months later, two machines supposedly serving the same role may diverge because one received a hotfix, one missed an update, or an operator made ad-hoc changes during an incident. Those changes may not exist in Git, lack build records, and are hard to reproduce.

Immutable images solve this by producing a pre-built, pre-tested server artifact. Each release produces a new image with a unique ID or digest. When the operating system, packages, or application must change, the pipeline builds a new image and deploys new machines from it. Running machines are not arbitrarily modified into untraceable versions.

This principle is commonly called **immutable infrastructure**. "Immutable" does not mean a VM never changes runtime state while running. It means the foundational artifact is treated as a fixed version after release; base software changes are made by building and deploying a new artifact rather than accumulating unmanaged edits on individual machines.

After this lesson, you will be able to:

- Distinguish immutable images from manually configured VMs.
- Explain the image creation, testing, release, and deployment lifecycle.
- Design reproducible and traceable image builds.
- Manage image versions, digests, provenance, SBOMs, and signatures.
- Separate environment configuration, secrets, and persistent data from images.
- Replace VMs by group using Rolling, Blue-Green, or Canary.
- Roll back to a known-good image and verify post-deployment health.
- Plan security updates, handle drift, and investigate incidents.

## 2. What Is an Immutable Image?

A VM image is a system template used to create VMs. Depending on the platform, an image may contain the operating system, packages, runtime, monitoring agents, baseline configuration, and pre-installed application. For example, a cloud provider may call it a machine image, VM image, or custom image; an image build tool can produce artifacts importable across multiple platforms.

An immutable image is built, tested, and released as an artifact with a unique identifier. Once released, the image's contents are never modified in place. If packages or base configuration need changes, a new image version is created.

### 2.1. Distinguishing Image, Instance, and Runtime State

| Concept | Meaning | Example |
| --- | --- | --- |
| Image | Built and released template artifact | Ubuntu base + runtime + agent + app release |
| Instance/VM | Machine created from a specific image | VM prod-17 running image build 2026.11.30.4 |
| Boot-time configuration | Parameters supplied at initialization | Environment, hostname, network, bootstrap metadata |
| Runtime state | State generated while the machine runs | Logs, caches, processes, temporary files |
| Persistent data | Data that must survive VM replacement | Database volumes, object storage, managed databases |

Do not store production databases, user files, or unique data on a VM's ephemeral disk if the VM replacement workflow can delete or replace the machine. Persistent data requires separate storage and lifecycle management.

### 2.2. An Image Is Not an Arbitrary Snapshot

A snapshot can be useful for backups or temporary environments, but it is not necessarily a good release artifact. A snapshot taken from a long-running machine may contain logs, credentials, caches, unknown state, and undocumented manual changes.

A release image requires a controlled creation process, defined inputs, testing, metadata, security controls, and traceability back to source/build.

## 3. Manual Editing vs. Immutable Images

| Criterion | Manual VM Editing | Immutable Image |
| --- | --- | --- |
| Change source | SSH/RDP, direct commands, console actions | Source definitions and image build pipeline |
| Consistency | Can vary between machines | Machines in the same release are built from the same artifact |
| Traceability | Depends on operator notes | Build ID, commit, image ID/digest, provenance |
| Reproducibility | Hard if all steps are not remembered | Rebuildable from definitions and pinned dependencies |
| Rollback | Must reverse changes individually or restore snapshots | Replace machines with a known-good image version |
| Testing | Often tested after live edits | Image can be tested before production use |
| Scale-out | New machines must repeat manual steps | New machines launch from the same image |
| Drift | Accumulates over time | Easy to detect machines diverging from the standard image |
| Security | Hard to prove package and patch levels | Can be scanned, signed, and policy-checked before release |

Direct edits are sometimes necessary for emergency incident mitigation or investigation. However, if such a change must persist, it must be brought back into source definitions, built into a new image, and redeployed. Otherwise, the next machine replacement may lose the hotfix or cause inconsistent behavior.

## 4. Image Lifecycle Architecture

A typical lifecycle:

~~~mermaid
flowchart TD
    A[Image definition and source] --> B[Build in isolated pipeline]
    B --> C[Install pinned packages and application]
    C --> D[Hardening and security scan]
    D --> E[Functional and boot tests]
    E --> F[Publish immutable image]
    F --> G[Record digest, provenance and approval]
    G --> H[Deploy to test environment]
    H --> I[Smoke and integration checks]
    I --> J[Promote same image to production]
    J --> K[Replace VM instances gradually]
    K --> L[Observe, verify and retain rollback image]
~~~

These steps can be automated with Packer, cloud-native image builders, or internal pipelines. Tool names vary by platform; the principle is that inputs, builds, tests, and artifacts must be explicitly managed.

### 4.1. Image Definition

Image definitions should reside in version control. They describe the base image, packages, runtime versions, application artifact, system configuration, hardening, and required agents.

### 4.2. Building in an Isolated Environment

The pipeline builds the image from a specified base image, installs version-pinned packages, adds the application from a pre-built artifact, and runs hardening steps. Avoid pulling unpinned "latest" packages because the same source definition could yield different images at different times.

### 4.3. Pre-Release Testing

Verify that the image boots, services start, users/groups are correct, ports and firewalls match policy, agents run, logs ship, and the application passes smoke tests. Run vulnerability scans and policy checks before marking the image ready.

### 4.4. Publishing and Promotion

Publish the image to the platform's image catalog or registry with an immutable ID. Store metadata linking the image to the commit, pipeline run, package inventory, and test results. When promoting from staging to production, use the exact verified image; never rebuild a separate artifact and give it the same version name.

## 5. What Should Be Baked into the Image?

The image should contain stable components shared across the server role that can be tested before running.

| Component | Typically Baked into Image? | Reason |
| --- | --- | --- |
| OS and security updates | Yes | Establishes a deterministic baseline |
| System packages and runtime | Yes | Avoids divergent installations at boot |
| Monitoring/logging agents | Yes, if versions are managed | Standardizes observability |
| Application binary | Yes, for app/VM release images | Ties app version to image |
| System service definitions | Yes | Allows testing startup and dependencies |
| Environment specifics like prod endpoints | Usually no | Varies by environment |
| Secrets and private keys | No | Avoids baking credentials into artifacts |
| User uploads and database data | No | Data has an independent lifecycle |
| Temporary caches and runtime logs | No | Reproducible or shipped to external storage |
| Machine identity/hostname | Assigned at provisioning | Each instance needs a unique identity |

Boundaries may vary by architecture. For instance, certain non-sensitive, stable config defaults might be baked into the image. However, secrets, user data, and per-instance identity information must be supplied at runtime or from dedicated management services.

## 6. What Must Be Supplied at Boot or Runtime?

Immutable images must be paired with external configuration so the same image can run across multiple environments without building per-environment images.

### 6.1. Externalize Configuration

Values such as environment name, database endpoints, feature flags, region, log destinations, and resource sizing can be provided via boot metadata, configuration services, or configuration management. Configuration should be separated by environment, versioned, and audited.

Configuration must be validated before the service accepts traffic. If configuration is invalid, the instance should fail startup or stay out of the load balancer rather than running with dangerous defaults.

### 6.2. Secret Management

Do not bake passwords, API keys, TLS private keys, tokens, or long-lived cloud credentials into images. Images may be copied across registries, test environments, and production; secrets baked into an image travel with every copy and are hard to revoke.

Fetch secrets from a secret manager or via workload identity when the instance starts or when the application needs them. Scope permissions per service/instance, enforce expiration, audit access, and maintain a rotation process. Avoid writing secrets into user-data, boot logs, or command history.

### 6.3. Machine Identity

Hostname, instance ID, certificate identity, and registration tokens must be bound to each individual instance. Do not bake shared hostnames or private keys into images. If cloned instances share the same machine identity, machines can collide or impersonate one another.

### 6.4. Persistent Data

Data that must survive VM replacement must live outside the image and instance lifecycle—for example, managed databases, object storage, network file systems, or volumes with explicit attach/detach policies. Before replacing a machine, identify which data is preserved, which can be regenerated, and which requires synchronization.

## 7. Building Reproducible Images

A reliable image build must be explainable and reproducible from recorded inputs.

### 7.1. Pin the Base Image

Specify the vendor, OS family, release, and base image ID/version. Do not write merely "Ubuntu latest" or "Windows Server current". A newer base image can alter packages, kernels, default security policies, and boot behavior.

### 7.2. Pin Packages and Dependencies

Use explicit package versions or controlled repository snapshots. Store dependency manifests/lockfiles and checksums where appropriate. If package repositories drop old versions, maintain a managed mirror or cache.

### 7.3. Pull Pre-Built Application Artifacts

The image pipeline should fetch binaries/packages already built and tested in CI. Do not compile an arbitrary source branch directly during production image creation. Tie the image to the commit and artifact digest.

### 7.4. Avoid Time-Dependent Builds

Sources of non-reproducible builds:
- Downloading from URLs pointing to mutable files.
- Unpinned package versions.
- Scripts fetching environment-varying secrets or configs.
- Embedding timestamps or random values into image contents.
- Installing extensions from uncontrolled repositories.
- Using mutable base image tags without recording digests or immutable IDs.

Even if a build cannot be strictly deterministic because providers generate varying metadata, capture sufficient inputs and build provenance to explain differences.

### 7.5. Idempotent Build Steps

Build scripts should execute in a clean environment, be repeatable, and not rely on prior machine state. Every step must fail explicitly if a package or check fails. Never mask installation errors by letting the pipeline continue.

## 8. Image Metadata, Provenance, and Identification

An immutable image only delivers operational value when the organization knows where it came from and what checks it passed.

### 8.1. Minimum Metadata

| Attribute | Example | Purpose |
| --- | --- | --- |
| Image ID | vm-app-2026.11.30.4 | Human-readable release name |
| Provider image identifier | AMI ID, Azure image version, GCE image name | Platform artifact identifier |
| Build ID | image-build-1842 | Traces back to the pipeline |
| Source commit | commit SHA | Identifies source definition |
| Application version | orders-api 4.8.2 | Identifies the application |
| Base image | Ubuntu release and image ID | Identifies the OS foundation |
| Package inventory | SBOM or package manifest | Lists components inside the image |
| Build timestamp | UTC timestamp | Timeline investigation |
| Builder identity | Pipeline/service account | Identifies who or what built the image |
| Test/scan result | Report ID and status | Gate verification |
| Signature/provenance | Attestation reference | Verifies origin and integrity |

### 8.2. Image Names and Immutable Identifiers

Names like `prod-web-latest` are readable but can be repointed to different contents. Use provider image IDs, immutable versions, or digests so deployments specify the exact artifact to run. Never rely solely on overwritable tags.

### 8.3. Provenance

Provenance describes which source, builder, dependencies, and process produced an image. It supports vulnerability investigations, verifies artifacts came through trusted pipelines, and proves production runs an approved build.

### 8.4. SBOM and Vulnerability Scanning

An SBOM lists the packages/software components inside an image. Combine this with scanning to find CVEs, licensing issues, and disallowed packages. Scans must evaluate severity, exploitability, exposure, and time-bound exceptions. A "zero CVEs" result at build time does not guarantee no new vulnerabilities emerge later; establish a re-evaluation and rebuild process.

### 8.5. Image Signing and Verification

Signing images or release metadata verifies that an artifact came from a trusted builder and was not tampered with post-release. Admission/deployment policies can accept only images with valid signatures and compliant provenance.

Do not verify signatures only at build time; verify them at promotion or deployment gates according to organizational trust policy.

## 9. Security Updates and Image Lifecycle

Immutable images do not mean building an image once and using it forever. OSes and packages continually receive new vulnerabilities, certificates change, and runtimes reach end-of-life.

An update process should include:

1. Monitoring OS, package, and runtime advisories.
2. Identifying which images are running in each environment.
3. Prioritizing image rebuilds from patched base images.
4. Running scans, boot tests, and application tests.
5. Publishing a new image version with distinct metadata.
6. Rolling out gradually via the rollout strategy.
7. Observing health, performance, and business outcomes.
8. Replacing old instances.
9. Retiring obsolete images per retention policy after the rollback window.
10. Logging exceptions and expiration dates if patching is delayed.

### 9.1. Do Not Patch Released Images In Place

If a package CVE is discovered, build a new image with the updated package. Retain the old image per retention policy for investigation and conditional rollback; flag vulnerable images so they are not promoted accidentally. If risk requires revocation, policies can block redeploying the old image.

### 9.2. Emergency Patches

Emergency patches still require versioned artifacts and traceability. Certain steps may be shortened under an emergency policy, but it must record which checks ran, which were skipped, and who accepted the risk. Complete remaining tests and update standard workflows afterward.

### 9.3. Retention and Cleanup

Retain enough image versions to roll back within the defined window and meet audit requirements. Never delete an image currently in use by instances or serving as a rollback target. Base cleanup on usage, retention, compliance, and incident status—not artifact age alone.

## 10. Deploying VMs from Immutable Images

Instead of updating in place, deployment provisions new instances from an approved image and brings them into service.

A reference flow:

1. Select the approved image ID/digest.
2. Provision new VMs in appropriate subnets, security groups, and placements.
3. Supply machine identity and environment configuration.
4. Retrieve secrets from the secret manager using the instance identity.
5. Wait for boot and startup checks.
6. Run health checks and synthetic smoke tests.
7. Register instances into the load balancer or service discovery.
8. Monitor traffic, errors, latency, and resource metrics.
9. Drain connections and remove old instances from the load balancer.
10. Terminate old instances once criteria pass and drain timeouts finish.

Old VMs should remain available as long as needed for rollback, factoring in operational cost and risk. For workloads with local state, design state migration or persistence before termination.

### 10.1. Cloud-Init or Bootstrap Scripts

Boot-time scripts can set hostnames, register monitoring, fetch secrets, mount volumes, and start services. Keep bootstrap short, idempotent, and logged. Do not use bootstrap to download the entire application and install arbitrary packages on every boot, otherwise machine creation remains dependent on networks, repositories, and timing.

If bootstrap changes significant behavior, version the script and configuration and test it alongside the image. Separate artifact preparation from attaching an instance to an environment.

### 10.2. Launch Templates or Instance Templates

Templates can reference image IDs, machine types, networks, identities, disks, and startup metadata. Templates also need versioning and review. Pairing an immutable image with an uncontrolled mutable template can still produce inconsistent machines.

### 10.3. Autoscaling

Autoscaling groups or managed instance groups should launch instances from approved images/templates. During scale-out, new machines must match the current group's release per policy. Do not let autoscaling inadvertently launch an old image simply because the template was not updated.

## 11. Combining Immutable Images with Rollout Strategies

Immutable images are how artifacts are packaged; Recreate, Rolling Update, Blue-Green, and Canary are how artifacts are put into service. The two concepts complement each other.

| Strategy | How Images Are Used | Key Observations | Rollback |
| --- | --- | --- | --- |
| Recreate | Provision VMs from new image after stopping old group | Downtime, boot time, readiness, queues | Re-provision VMs from old image |
| Rolling Update | Replace a portion of VMs with new instances | Capacity, mixed-version compatibility, health | Halt replacement and recreate instances from stable image |
| Blue-Green | Provision Blue and Green pools from two image versions | Double capacity, route cutover, session drain | Shift traffic back to Blue pool |
| Canary | Provision a small VM group from new image and route partial traffic | Traffic share, samples, errors, latency, dependencies | Return traffic to old version and isolate Canary group |

### 11.1. Recreate

Appropriate when downtime is acceptable, workloads are simple, or running two groups concurrently is unnecessary. Measure stop, provisioning, boot, and synthetic pass times. If the new image boots slowly, downtime may exceed expectations.

### 11.2. Rolling Update

Replaces VMs in batches to maintain capacity. Define minimum serving instances, batch size, health gates, drain timeouts, and failure behavior. Application versions and schemas must stay compatible while two images coexist.

### 11.3. Blue-Green

Builds a new pool in parallel and tests before cutover. Account for doubled resource costs and verify the old pool retains capacity throughout the rollback window. Shifting traffic back to Blue is only safe when Blue can read data written by Green.

### 11.4. Canary

Only a small subset of instances or traffic runs the new image. Use load balancers, routing layers, or cohort assignments to control exposure. Observe by image version and cohort rather than aggregate metrics alone. If errors appear, route traffic back to the old pool and inspect side effects.

## 12. Drift and Out-of-Band Change Detection

Drift occurs when a VM's actual state differs from its declared standard image and configuration. Drift can stem from manual edits, automatic package updates, self-modifying agents, non-idempotent bootstrap scripts, or emergency fixes never committed back to source.

### 12.1. Common Types of Drift

- Package versions differing from the image manifest.
- Modified service files or startup configurations.
- Users/groups, permissions, or firewalls diverging from baseline.
- Disabled or misconfigured monitoring/security agents.
- Application binaries replaced outside the pipeline.
- Incorrect certificate or trust store versions.
- Manually created scheduled tasks or cron jobs.

### 12.2. Detecting Drift

Compare inventory/runtime facts against the image manifest or desired configuration using configuration management, endpoint management, vulnerability scanners, and audit logs. Monitor file integrity on sensitive paths. For cloud VMs, combine instance metadata and image IDs to track which machine runs which artifact.

Not every runtime change is unwanted drift. Logs, caches, and temporary data are expected runtime state. Clearly classify which files/configs/packages must stay immutable and which files/states may vary.

### 12.3. Remediating Drift

If a change is unauthorized, investigate its origin and replace the instance with a standard image after preserving necessary evidence. If it is a valid hotfix, port the change to the source definition, build a new image, test, and release. Do not blindly run "sync" commands that might erase incident traces or required data.

### 12.4. Emergency Changes

During incidents, direct edits may be needed for rapid recovery. Record who acted, timestamp, commands, scope, rationale, and outcome. Once stabilized, commit the change to source, build a new image, and replace affected instances. Set an expiration deadline on emergency drift so exceptions do not become permanent.

## 13. Image and Build Pipeline Security

The image build pipeline is part of the supply chain. If the builder or base image is compromised, released images could carry malware or leaked credentials.

Recommended controls:

- Use only base images from approved sources.
- Pin versions and verify checksums/signatures when fetching artifacts.
- Run builders in isolated environments with least privilege.
- Never grant production credentials to untrusted build scripts.
- Scan packages and hardening configurations.
- Strip compilers, package caches, and unnecessary temporary files from final images where appropriate.
- Do not store secrets, tokens, or SSH private keys in image layers.
- Sign artifacts and store provenance.
- Restrict who can publish or promote images.
- Verify image signatures before launching VMs if supported by the platform.
- Retain audit records for builds, publishes, approvals, and deployments.

### 13.1. Least Privilege for Image Builders

The builder only needs permission to read required sources/artifacts and write images to permitted catalogs/registries. It must not hold administrative permissions over the entire production account. Separate builder identity from runtime instance identity.

### 13.2. Sanitizing Images

Remove temporary credentials, shell history, package caches, and unnecessary build files. However, do not delete logs or metadata needed for audits if required by policy. Inspect image layers before publishing because deleting a file in a later layer may not remove sensitive data written in an earlier layer.

### 13.3. Hardening Baseline

Apply OS configurations per organizational baseline: accounts, SSH/RDP, firewalls, auditing, time sync, certificate trust, logging, and endpoint protection. Document workload-specific exceptions and enforce them via automated policies.

## 14. Observing and Verifying VMs After Replacement

Every instance should carry sufficient metadata for dashboards to correlate runtime telemetry with image releases.

Track:

- Image ID/version and application version.
- Instance ID, region/zone, environment, and role.
- Build ID or release ID.
- Boot duration and startup failures.
- Health/readiness and load balancer target state.
- CPU, memory, disk, network, and process saturation.
- Error rates, latency, and synthetic journeys by image version.
- Drift/security findings.
- Logs/traces tagged with release metadata.

An instance marked `Running` by a cloud provider does not mean the service is `Ready`. Verify application-level health and critical user journeys before routing traffic.

### 14.1. Layered Health Checks

1. **Infrastructure:** VM provisioned, network and disks attached properly.
2. **OS:** boot finished, essential background services active.
3. **Application:** process started, ports and dependencies ready.
4. **Traffic:** load balancer health checks pass, real requests reach the instance.
5. **Business:** synthetic journeys or test transactions succeed.

If any layer fails, do not promote the instance simply because earlier layers passed.

### 14.2. Correlating with Releases

Attach release ID and image version to logs, metrics, or inventory. When latency rises, teams can distinguish regressions isolated to the new image from pool-wide issues. Avoid using instance IDs or user IDs as high-cardinality metric labels if your monitoring backend cannot handle them; use logs/inventory to drill down.

## 15. Rolling Back with a Known-Good Image Version

With immutable images, rollback usually means launching new instances from a previous image version and shifting traffic back to that pool. There is no need to manually revert individual packages on running machines.

Reference procedure:

1. Identify the failing release via image ID, build ID, and deployment event.
2. Pause the rollout or halt creating additional instances from the new image.
3. Verify the previous image version is still retained and not revoked due to critical vulnerabilities.
4. Verify the old image is compatible with current schemas, events, configs, and data.
5. Launch or reopen an instance pool from the old image.
6. Wait for infrastructure, OS, application, and load balancer health checks to pass.
7. Shift traffic back to the old pool per the defined strategy.
8. Monitor critical journeys, errors, latency, and dependencies.
9. Drain/terminate failing instances after preserving forensic evidence.
10. Record the release decision and rollback reason.

### 15.1. Rollback Is Not Always Re-Running the Old Image

If the old image has an actively exploited vulnerability, expired certificates, or data incompatibilities, do not redeploy it into production solely because it was the prior release. Rebuilding from stable source on a patched base image or rolling forward with a hotfix may be required.

### 15.2. Databases and Persistent Data

Image rollback does not revert the database to its earlier state. If the new version wrote schemas or data unreadable by the old version, shifting traffic back to the old image can cause errors or corrupt data.

Use backward-compatible migrations, Expand-Migrate-Contract, feature flags, and reconciliation. Keep expanded schemas during the rollback window while the old version still reads them. Data restoration is a separate procedure requiring evaluation of RPO and transactions created after the recovery point.

### 15.3. Controlled Retention of Old Images

Retain prior image versions during the retention window for rollback and auditing. Label status clearly: approved, deprecated, revoked, or blocked. An image revoked due to compromise must never be redeployed merely because it remains in the catalog.

## 16. Example Image Build and Release Pipeline

The example below is a tool-neutral logical flow, not syntax for a specific CI tool:

~~~text
INPUTS
  source_commit
  base_image_id
  package_lock
  application_artifact_digest
  image_definition_version

BUILD
  create_clean_builder
  verify_base_image
  install_pinned_packages
  install_application_artifact
  apply_os_hardening
  configure_monitoring_agent
  remove_temporary_credentials_and_files

VALIDATE
  verify_image_boot
  verify_services_and_ports
  run_application_smoke_tests
  scan_vulnerabilities
  generate_sbom
  verify_policy

PUBLISH
  publish_new_immutable_image
  record_provider_image_id
  record_build_provenance
  sign_image_or_attestation

PROMOTE
  deploy_same_image_to_staging
  run_integration_and_synthetic_checks
  approve_release
  deploy_same_image_to_production
  observe_and_record
~~~

### 16.1. What to Store in the Build Record

- Source commit and image definition version.
- Base image identifier.
- Package manifest/lockfile.
- Application artifact digest.
- Builder identity and pipeline run ID.
- Published image ID/digest.
- SBOM, scan reports, and signature/attestation.
- Boot, smoke, and integration test results.
- Promotion approver or policy decision.

### 16.2. Why Promote the Exact Same Image?

If staging and production build two separate images, differences can creep in from package repositories, build timing, or environment variables. Promoting the exact verified artifact eliminates one source of variability. Environment configurations may differ, but need separate versioning and validation.

## 17. Incident Investigation and Troubleshooting

When instances from a new image fail, investigate layer by layer rather than logging in and applying random fixes.

| Symptom | Layer to Inspect | Evidence |
| --- | --- | --- |
| VM fails to boot | Image, hypervisor, boot config, disk/drivers | Console logs, boot diagnostics, image metadata |
| VM boots, service fails to start | OS packages, service units, bootstrap | System logs, startup logs, dependencies |
| Service starts, fails Readiness | Config, secrets, network, dependencies | Application logs, health endpoints, traces |
| Receives no traffic | Load balancer, security groups, routes, target health | Listener/target state, network flow logs |
| Only new image fails | Build inputs, package diff, app artifact | SBOM diff, build provenance, release timeline |
| Both old and new images fail | Dependencies/shared config/platform | DB, DNS, identity, network, provider metrics |
| New VMs have different config | Boot metadata, config source, template version | Config revision, audit logs, instance metadata |
| Drift increases post-boot | Bootstrap/agents/automation | File integrity, package inventory, command/audit history |
| Scale-out launches wrong image | Launch/instance template | Template version and image ID |
| Rollback still fails | Schemas, queues, caches, sessions, external side effects | Data reconciliation, event logs, dependency traces |

### 17.1. Comparing Good and Failing Images

Use metadata, package inventories, build definitions, and test results to pinpoint differences. Compare:
- Base image and kernel.
- OS package versions.
- Runtime/libraries.
- Application artifact.
- Service definitions and permissions.
- Agent/security policies.
- Boot metadata and external configuration.

Do not jump to conclusions from image names or timestamps alone.

### 17.2. Preserve Evidence Before Replacing Failing Instances

If investigation is required, collect console logs, system logs, application logs, audit records, package inventories, and instance details. Comply with data protection and secret policies. Afterward, isolate or terminate the instance per runbook. Do not edit in place before preserving evidence if editing could destroy needed traces.

## 18. Lab Exercise: Migrating from Hand-Edited VMs to Immutable Images

A team operates 12 VMs for the `orders` service. Each machine had packages installed and the app updated over SSH. Whenever errors occurred, engineers fixed a VM directly and noted it in a ticket. Three months later, inventory shows machines running three runtime versions and two monitoring agent versions. The team wants to standardize on immutable images.

Perform the following:

1. Identify current risks caused by manual edits.
2. List components to bake into the image versus those supplied at runtime.
3. Propose minimum metadata to trace an image release.
4. Design a pipeline to build, scan, test, and publish images.
5. Describe how to deploy the new image via Rolling Update.
6. Define health gates before draining old VMs.
7. Establish a rollback plan to the prior image version.
8. Explain how to handle an emergency hotfix applied directly on a VM.
9. Propose drift detection methods and a security rebuild schedule.
10. Specify which data must never be stored in the image.

### Reference Solution Approach

Key risks include inconsistent configurations, uncertainty about which machines have hotfixes, difficult reproducibility, fragile scale-out, and unreliable rollback. Begin by inventorying every VM, recording package/runtime/agent versions, gathering known changes, and defining the target baseline.

Bake the patched OS, pinned packages, runtime, application artifact, monitoring/security agents, and service definitions into the image. Supply hostname, environment, endpoints, machine identity, and secrets at boot/runtime. Keep databases, user uploads, logs, and persistent state outside the image.

The pipeline takes source commit, image definition, base image ID, and application artifact digest; builds in a clean environment; scans; runs boot tests; runs smoke tests; generates SBOM/provenance; signs; and publishes the image. Each release records image ID, build ID, commit, base image, package inventory, and test records.

Deploy in batches while maintaining capacity, provisioning new VMs, waiting for health checks and synthetic orders journeys to pass before draining old VMs. Monitor errors/latency by image version and dependencies. If v2 fails, pause rollout, recreate or reopen the pool from the old image, verify compatibility, and shift traffic back to the old pool. Never roll back a database by swapping images.

Direct hotfixes must be logged, committed back into image definitions or source code, built into a new image, and redeployed. Meanwhile, flag the VM with emergency drift and assign an owner/deadline. Detect drift using inventory, configuration compliance, and audit logs. Rebuild on a schedule or upon security advisories rather than waiting for the next application release.

## 19. Immutable Image Release Checklist

### Image Definition and Build

- [ ] Image definition is in version control.
- [ ] Base image ID/version is pinned and from a trusted source.
- [ ] Packages and dependencies are pinned or pulled from repository snapshots.
- [ ] Application artifacts are referenced by digest/checksum.
- [ ] Builds run in a clean environment and are reproducible.
- [ ] Build scripts fail explicitly if installation or validation fails.

### Security and Provenance

- [ ] Builder runs with least privilege.
- [ ] No secrets, private keys, or long-lived credentials exist inside the image.
- [ ] Hardening baseline and policy checks are applied.
- [ ] SBOM and vulnerability scans are generated.
- [ ] Image ID/digest, build ID, source commit, and provenance are recorded.
- [ ] Artifacts are signed and verified per policy.
- [ ] Images with critical vulnerabilities are flagged or revoked.

### Deployment and Runtime

- [ ] Environment configuration is externalized and versioned.
- [ ] Machine identity is provisioned uniquely per instance.
- [ ] Persistent data resides outside the image/instance lifecycle.
- [ ] Boot, OS, application, and load balancer health checks pass.
- [ ] Synthetic critical journeys pass before receiving traffic.
- [ ] Rollout batches maintain sufficient capacity and drain properly.
- [ ] Dashboards display image version, release ID, and actual traffic.

### Rollback and Operations

- [ ] Previous image version remains within the retention window and is assessed safe.
- [ ] Database/event/cache/session formats are compatible with the rollback image target.
- [ ] Runbooks cover pausing, traffic switching, draining, and verification.
- [ ] Inventory and drift detection are in place.
- [ ] Emergency changes are audited with deadlines to merge back into source.
- [ ] Rebuild schedules trigger when base images or packages receive patches.
- [ ] Cleanup never deletes active images or rollback targets.

## 20. Operational Principles to Remember

Immutable images transform servers from collections of manual edits into identifiable, testable, releasable, and reproducible artifacts. Every OS, package, or foundational application change must produce a new image version. Promote the exact verified artifact across environments and store enough metadata to trace back to source, builder, dependencies, tests, and approvals.

Separate environment configuration, secrets, machine identity, and persistent data from images. Deploy by provisioning new instances, verifying from infrastructure up through business journeys, then shifting traffic and draining old machines according to the rollout strategy. Rolling back to an old image is safe only when data, schemas, queues, and dependencies remain compatible.

If manual edits are unavoidable during an incident, document them thoroughly, preserve evidence, and bring changes back into source definitions to build a new image. Monitor drift, apply security updates, and rehearse rollbacks regularly. That way, every production VM can answer three questions: which image it was built from, how that image was built and tested, and which version can replace it upon failure.
