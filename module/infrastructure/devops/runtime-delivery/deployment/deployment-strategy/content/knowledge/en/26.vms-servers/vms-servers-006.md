# Distinguishing Full Machine Replacement from In-Place Application Updates

## 1. Two Ways to Deliver a New Version to Servers

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

For systems running on virtual machines (VMs) or servers, a release can be deployed in two primary ways:

- **Full machine replacement (machine replacement):** provision new machines from a prepared image with the application version and baseline configuration baked in; bring the new machines into service and remove the old machines from the pool.
- **In-place application update:** keep the existing running VM/host, update the application package or binary and required configuration, and restart/reload the service on that same machine.

Both approaches deliver a new application version, yet differ in the unit of deployment. Machine replacement replaces the entire compute unit and runtime environment. In-place update replaces only the application component on an existing machine, retaining the OS, VM identity, disks, and most machine state.

For example, rather than SSHing into 20 VMs to install a new package, operations can build a VM image containing that package, provision 20 new VMs from the image, and gradually replace the old pool. Conversely, the team can use Ansible, Systems Manager, or a configuration management agent to update the package across the 20 running VMs without replacing the VMs.

Neither approach is universally better. Machine replacement yields consistent, reproducible environments and curbs accumulated drift, but requires time and capacity to create new machines. In-place updates reuse existing machines, saving resources and speeding up small changes, yet risk inconsistent machine states, package conflicts, or partial-update failures.

After this lesson, learners can:

1. Explain the differences between machine replacement and in-place application updates.
2. Distinguish application updates from OS image replacement or OS patching.
3. Design immutable images and new VM provisioning workflows.
4. Safely update packages/applications on live serving machines.
5. Choose among rolling replacement, blue-green, or in-place batch updates.
6. Manage health checks, load balancer draining, and capacity.
7. Ensure compatibility for data, sessions, disks, and network identities.
8. Choose rollback methods appropriate for each deployment approach.
9. Compare downtime, resources, complexity, and operational risk.

## 2. Concepts and Boundaries of Both Approaches

### 2.1. Full Machine Replacement

Machine replacement creates a new VM/instance from a versioned image or template. The image typically includes:

- Approved operating system and patches.
- Runtimes and system packages.
- Monitoring, security, and configuration management agents.
- Application binary/package.
- Secret-free baseline configuration.
- Startup scripts or systemd service definitions.
- Metadata and version information.

Typical workflow:

1. Build a new image from a verified base image.
2. Test and scan the image.
3. Provision new VMs from the image.
4. Bootstrap environment-specific configs and fetch secrets from a secret manager.
5. Wait for application startup, warm-up, and health checks.
6. Register new VMs with the load balancer or service discovery.
7. Shift traffic by batch or weight.
8. Drain old VMs.
9. Terminate or retain old VMs during the rollback window.

Old machines remain alive during overlap if required by the strategy. Once new VMs serve stably, old machines are terminated.

### 2.2. In-Place Application Update

In-place application updates modify software on an existing machine. The VM/host retains:

- Instance identity or hostname.
- Current OS and kernel.
- Attached disks/volumes.
- Network interfaces and most network identity.
- Baseline agents and existing machine configuration.
- Certain local caches or data.

Typical workflow:

1. Select a batch of machines to update.
2. Verify health and remaining capacity.
3. Drain machines from the load balancer.
4. Download the new package/binary and verify checksum/signature.
5. Install into a new path or release directory.
6. Update symlinks/configs/service definitions.
7. Restart or reload the application.
8. Wait for health checks and smoke tests.
9. Return machines to the pool.
10. Proceed to the next batch.

If a package manager or install script overwrites a running binary directly, recovery mechanisms are needed for interrupted installs. A release-directory layout with atomic symlink switching makes version transitions much cleaner.

### 2.3. Do Not Confuse Application Updates with OS Updates

An in-place application update is not the same as an in-place OS update.

| Change | Example | Unit of Change |
|---|---|---|
| In-place application update | Installing `orders-api` 2.4 on existing VMs | Application package/process |
| In-place OS patch | Updating kernel or OpenSSL on existing VMs | OS/foundational packages |
| Machine replacement | Launching new VMs from an image containing standardized OS and app | Entire VM/instance |
| Container replacement | Creating a new container from a new image | Container runtime unit |

OS patches may require reboots and affect the kernel, drivers, or shared libraries. Therefore, even when scheduling only an application update, operators must know whether the package pulls in OS dependencies or triggers a reboot.

## 3. Quick Comparison

| Criterion | Full Machine Replacement | In-Place Application Update |
|---|---|---|
| Unit of change | New VM/instance | Package/process on existing VM |
| OS baseline | Swappable via standardized image | Usually retained |
| Temporary resources | Requires running old and new machines concurrently | Generally uses existing machines |
| Uniformity | High when images come from the same pipeline | Can diverge due to per-machine history |
| Per-machine speed | Slower due to provisioning and bootstrap | Often faster for small packages |
| Rollback | Shift traffic back to old machines or recreate from old image | Reinstall old package or switch release symlink |
| Drift risk | Reduced by replacing from standard images | Increases without strict package/config control |
| Machine state | Clean, minimal accumulated history | Retains old caches, files, and configs |
| Best fit | Stateless fleets, autoscaling, image-based ops | Machines with long provision times or sticky identity |
| Prerequisites | Image pipeline, capacity, bootstrap, network registration | Package management, orchestration, host-level rollback |

Machine replacement prioritizes reproducibility and standardization. In-place updates prioritize update speed on an existing fleet and avoiding the cost of provisioning new machines.

## 4. Machine Replacement: Launching Machines from Standardized Images

### 4.1. Golden Images and Immutable Infrastructure

A golden image is a baseline image tested and approved by the organization. It can contain the OS, base packages, agents, runtimes, and application. A solid image includes:

- Base image identified by version or digest.
- Version-pinned package list.
- Security patch baseline.
- No embedded long-lived credentials or secrets.
- Startup services and health endpoints.
- Logging/monitoring agents.
- Metadata recording build ID, source commit, and image version.
- Pre-publish scans and tests.

Immutable infrastructure is an operating model where provisioned machines are not arbitrarily edited into different configurations. When changes are needed, build a new image and replace machines with new instances. Emergency live edits on a VM may sometimes be required, but must be logged and merged back into the image pipeline to prevent drift.

### 4.2. Image Creation Workflow

An image pipeline can include:

~~~mermaid
flowchart TD
    A["Approved base image"] --> B["Install OS packages and runtime"]
    B --> C["Install application artifact"]
    C --> D["Apply hardening and agents"]
    D --> E["Run image tests and vulnerability scan"]
    E --> F{"All image gates pass?"}
    F -->|No| X["Reject image"]
    F -->|Yes| G["Publish immutable image version"]
    G --> H["Create replacement instances"]
    H --> I["Bootstrap environment-specific config"]
    I --> J["Health and smoke checks"]
    J --> K["Register and shift traffic"]
    K --> L["Drain and retire old instances"]
~~~

Image pipelines should produce reproducible artifacts. If the same source and build inputs yield unexplained image differences, investigate the cause before promoting.

### 4.3. Do Not Bake Secrets into Images

Images can be reused across environments and retained for long periods. Never embed private keys, database passwords, API tokens, or environment credentials inside images.

At instance startup:

- Authenticate via instance role or workload identity.
- Fetch secrets from a secret manager.
- Load environment-specific configuration.
- Record config version/reference.
- Never print secrets into startup logs.

If an image is shared or stored in a registry, baked-in secrets expand blast radius and complicate rotation.

### 4.4. Bootstrap Must Be Idempotent

Bootstrap scripts may re-run on VM reboots or provisioning retries. They must:

- Check state before creating resources.
- Avoid creating duplicate users, files, or services.
- Enforce timeouts and step-by-step logging.
- Avoid destructive migrations.
- Avoid pulling unverified mutable artifacts.
- Distinguish retryable from non-retryable errors.

Long or external-network-dependent bootstraps slow down instance launches. Stable base packages should be baked into the image; environment-varying configs and secrets should be injected at boot.

## 5. Rolling Replacement Across a VM Fleet

### 5.1. How It Works

Rolling replacement swaps a subset of old instances for new ones in batches, keeping fleet capacity available throughout the transition.

Example 12-VM fleet:

1. Provision 2 new VMs.
2. Wait for health and backend registration.
3. Route traffic to the 2 new VMs.
4. Drain 2 old VMs.
5. Terminate the 2 old VMs.
6. Repeat for the next batch.

Machines replaced per batch depend on capacity, startup duration, load level, and recovery speed.

### 5.2. Instance Refresh and Autoscaling Groups

Many cloud providers support fleet updates via new launch templates or instance configurations. Instance refresh can replace instances proportionally, verify health, and bound unavailable instances.

Key settings:

- Desired capacity.
- Minimum healthy percentage.
- Maximum healthy percentage or surge capacity.
- Warm-up time.
- Health check type.
- Skip matching or replace only instances older than a version.
- Rollback policy if refresh fails.
- Checkpoints and bake time between batches.

Exact field names and behaviors vary by cloud provider. Read your platform's contract rather than applying generic numbers across all autoscaling groups.

### 5.3. Capacity Math During Machine Replacement

Suppose a service needs 10 VMs for peak traffic. If you have only 10 VMs and stop 2 old machines before launching new ones, capacity drops to 8. If peak load already consumes 85% capacity, losing 20% of the fleet causes overload.

Account for:

- Capacity needed for peak traffic.
- Concurrent old and new VMs running.
- Startup and warm-up duration.
- Node/instance quotas and subnet IPs.
- Load balancer target quotas.
- Database connection spikes when new VMs boot.
- Autoscaler reaction time.
- Headroom for zone/node failures.

### 5.4. Checkpoints and Bake Time

Checkpoints pause to observe the fleet after each batch before advancing. Bake time is the observation period after new instances take traffic.

A batch should not be considered successful merely because the VM booted. Verify:

- Instance health.
- Application health.
- Request success and latency.
- Dependency load.
- Business metrics.
- Absence of new errors in logs/traces.
- Stability of new instances after receiving traffic.

If gates fail, stop subsequent batches and decide between rollback or forward fix.

## 6. Blue-Green with Two Server Fleets

Blue-Green on VMs maintains two independent machine groups:

- Blue: the serving fleet.
- Green: the fleet created from the new image.

Green is provisioned, bootstrapped, and checked before accepting traffic. After health and smoke tests pass, the router switches traffic to Green. Blue stays available throughout the rollback window.

### 6.1. Deployment Flow

1. Confirm Blue is healthy with sufficient capacity.
2. Build/publish the Green image.
3. Provision the Green fleet in parallel.
4. Load environment-specific config and secrets.
5. Run warm-up and synthetic tests.
6. Register Green with the load balancer at weight 0 or test scope.
7. Shift partial traffic if permitted by policy.
8. Cut over traffic.
9. Observe the stability window.
10. Retain Blue for rollback.
11. Decommission Blue after the release closure gate passes.

### 6.2. Benefits and Costs

Benefits:

- Rapid traffic rollback to Blue.
- Clean separation between two images/fleets.
- Easy verification of artifacts and configuration.
- Synthetic testing on Green before cutover.
- Preserves the old environment for investigation.

Costs:

- Nearly double capacity needed during overlap.
- Managing two pools and two health sets.
- Database/session/cache compatibility required during coexistence.
- Synchronizing configs, secrets, and routing policies.
- Cost of keeping Blue during the rollback window.

Blue-Green fits when fast cutover is required and the system can afford running two fleets concurrently.

## 7. In-Place Application Updates: Updating Packages on Running Machines

### 7.1. Release Directory Management

A safe approach installs each version into a dedicated directory:

~~~text
/opt/orders-api/
  releases/
    2.3.0/
    2.4.0/
  current -> releases/2.4.0/
  shared/
    logs/
    uploads/
~~~

Procedure:

1. Download the new version artifact.
2. Verify signature/checksum.
3. Extract into the new release directory.
4. Load or verify compatible configuration.
5. Run validation or self-tests.
6. Drain the host from the load balancer.
7. Atomically switch the `current` symlink to the new release per filesystem semantics.
8. Restart/reload the service.
9. Wait for health and smoke tests.
10. Return the host to the pool.
11. Retain the old release directory during the rollback window.

Avoid overwriting binary files actively in use by a running process whenever possible. Installing into a separate directory ensures that if installation fails, the active release remains intact until the version switch.

### 7.2. Systemd Service Example

~~~ini
[Unit]
Description=Orders API
After=network-online.target
Wants=network-online.target

[Service]
User=orders
Group=orders
WorkingDirectory=/opt/orders-api/current
ExecStart=/opt/orders-api/current/bin/orders-api
Restart=on-failure
RestartSec=3
EnvironmentFile=/etc/orders-api/runtime.env

[Install]
WantedBy=multi-user.target
~~~

The service uses the `current` symlink to point to the active release. When changing versions, restarting the service launches the new process with the updated binary. Specific configuration must align with your runtime and organizational secret management.

### 7.3. Updating via Package Manager

If the application is packaged as RPM/DEB or similar:

- Verify repositories and signing keys.
- Pin package versions.
- Check dependencies and conflicts.
- Pre-download packages before draining if possible.
- Install in batches.
- Inspect post-install scripts.
- Restart services on schedule.
- Verify the actual installed package version afterward.

Package managers may execute scripts during installation. Scripts must be idempotent, have timeouts, and avoid breaking the old state before the new package is ready.

### 7.4. Updating via Configuration Management

Ansible, Puppet, Chef, Salt, or equivalent tools can orchestrate fleet updates.

Condensed Ansible example:

~~~yaml
- name: Update orders-api package
  hosts: orders_api
  serial: 2
  become: true
  tasks:
    - name: Drain host from load balancer
      ansible.builtin.command:
        cmd: /usr/local/bin/lb-drain orders-api
      changed_when: true

    - name: Install approved application version
      ansible.builtin.package:
        name: orders-api
        state: present
        version: "2.4.0"

    - name: Restart application
      ansible.builtin.service:
        name: orders-api
        state: restarted

    - name: Wait for application health
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/readyz
        status_code: 200

    - name: Return host to load balancer
      ansible.builtin.command:
        cmd: /usr/local/bin/lb-enable orders-api
      changed_when: true
~~~

This is a conceptual example; package modules and version parameters vary by OS and repository. In production, drain/enable should use idempotent APIs or dedicated modules rather than uncontrolled shell commands. Include block/rescue handling so hosts are not left permanently drained if an update step fails.

### 7.5. Batch Size and Serial Updates

Do not update all hosts simultaneously. Use batches to bound blast radius:

- One host for critical or low-replica services.
- Two to three hosts for small fleets, depending on capacity.
- Percentage batches for large fleets.
- Pause between batches to observe.
- Never start a new batch until the previous batch passes health gates.

Batch size must be based on remaining capacity, not host count alone.

## 8. Health Checks, Draining, and Traffic Shifting

Both machine replacement and in-place updates require traffic control.

### 8.1. Layered Health Checks

Distinguish:

- Instance health: is the VM/host up and network-reachable?
- OS health: are disk, memory, CPU, filesystems, and service manager healthy?
- Application health: can the process and endpoints serve requests?
- Backend health: does the load balancer mark the target healthy?
- Business health: do business requests succeed?

A VM booting successfully does not mean the application is ready. A 200 response from an endpoint also does not prove business flows work.

### 8.2. Draining Before In-Place Updates

For in-place updates, drain the host from the load balancer before restarting the application. The sequence should:

1. Stop routing new requests.
2. Wait for the load balancer/gateway to propagate.
3. Wait for in-flight requests to finish.
4. Handle long-lived WebSocket/gRPC/HTTP2 connections.
5. Verify active request counts drop to safe levels.
6. Install the package and restart.
7. Run health/smoke tests.
8. Re-enable the host.

Restarting before draining can reset in-flight requests or return errors.

### 8.3. Draining During Machine Replacement

For machine replacement:

- Register new instances.
- Wait for target health.
- Shift traffic gradually to new instances.
- Deregister old instances.
- Wait for deregistration delay and connection draining.
- Terminate old machines.

If the load balancer supports slow start, traffic to newly healthy instances can ramp gradually. Slow start does not replace startup/readiness; unready instances must stay outside the traffic pool.

### 8.4. Sessions and Local State

If sessions reside in an old VM's memory, replacing the machine or restarting the app drops user sessions. Use a shared session store, stateless tokens, or state migration mechanisms.

Other local components:

- File uploads.
- Caches.
- Temporary data.
- Local databases.
- Job checkpoints.
- Queue offsets.
- Certificates/private keys.
- Machine-specific licenses.

Before replacing a machine, identify which data is ephemeral and which must be persisted/replicated. Never rely on a VM's local disk if the replacement workflow can terminate instances at any time.

## 9. Data and State During Machine Replacement or In-Place Updates

### 9.1. Stateless Applications

Machine replacement is easiest when VMs hold only binaries, runtime configs, and rebuildable caches. User state and business data live in shared services or durable storage.

When replacing VMs:

- Launch new machines.
- Load configs/secrets.
- Connect to shared databases/caches/brokers.
- Warm up.
- Shift traffic.
- Terminate old machines.

If an app stores files or sessions locally, migrate or externalize them first.

### 9.2. Stateful Workloads

For databases, queue brokers, or apps with local persistent state, machine replacement is more complex:

- Persistent volumes may need detaching/reattaching.
- Replicas must sync before promotion.
- Cluster quorum requires sufficient members.
- On-disk formats may be incompatible with older binaries.
- Host identity or node IDs may be stored in metadata.
- Failover may shift the leader/primary.

Never terminate a stateful VM merely because a replacement instance booted. Maintain dedicated runbooks for replication, backup, restore, failover, and data integrity.

### 9.3. In-Place Updates on Machines with Local State

In-place updates preserve disks and identity, which can be convenient when local data must stay put. Still, updating binaries can change schemas or local file formats. If the new version writes a format unreadable by the old version, rolling back the package is insufficient.

Ensure:

- Backups or snapshots before risky changes.
- Versioned local data formats.
- Old binaries can read new data during the rollback window.
- Migrations or converters are available.
- Post-update consistency checks run.

### 9.4. Expand–Migrate–Contract

When database or local data schemas change, follow a compatible sequence:

1. Expand: add the new schema while the old version still operates.
2. Deploy code capable of reading both old and new formats.
3. Migrate/backfill data in batches.
4. Switch reads/writes to the new format.
5. Observe and verify no old readers remain.
6. Contract in a later release after the rollback window ends.

Do not run destructive migrations before all old instances are replaced and recovery procedures are verified.

## 10. Rolling Back Machine Replacement

### 10.1. Routing Rollback to the Old Fleet

If the old fleet still exists and is healthy:

1. Halt promotion.
2. Confirm the old fleet has sufficient capacity.
3. Shift traffic back to the old target group/pool.
4. Verify new requests arrive at the old fleet.
5. Drain the new fleet.
6. Retain the new fleet for investigation.
7. Verify data/session compatibility.

This is the fastest rollback in Blue-Green or rolling replacement when the old pool has not been terminated.

### 10.2. Recreating from the Old Image

If old machines were already deleted:

- Identify the old image version/digest.
- Restore the launch template or instance template.
- Provision new VMs from the old image.
- Load matching configs and secrets.
- Wait for health and warm-up.
- Register targets and shift traffic.
- Verify business flows.

This rollback takes provisioning time comparable to a fresh deployment. Retain old images and config revisions long enough.

### 10.3. Do Not Roll Back Images When Data Is Incompatible

If the new image wrote schemas or state unreadable by the old image, do not immediately re-provision the old image into production. Rolling forward, deploying adapters, or repairing data first may be necessary.

Machine rollback restores only the runtime. It does not automatically revert databases, queues, sessions, or external side effects.

## 11. Rolling Back In-Place Application Updates

### 11.1. Package Rollback

If the package manager retains old versions, the previous package version can be reinstalled. Verify:

- Is the old package still in the repository/cache?
- Are dependencies for the old package still available?
- Are post-install scripts reversible?
- Is service configuration still compatible?
- Are data formats still compatible?

Never assume package downgrades are always safe. Some packages run forward-only migration scripts.

### 11.2. Release Directory Rollback

With a versioned release layout:

1. Drain the host.
2. Point the `current` symlink back to the old release directory.
3. Restart the service.
4. Wait for readiness and smoke tests.
5. Re-enable the host.
6. Check logs and business metrics.

Switching the symlink changes only the target binary; external configs and data retain their current state. Verify the old code is compatible with current configs/data.

### 11.3. Interrupted Updates

If an update fails mid-way:

- Keep the host drained.
- The package manager may hold locks or incomplete transactions.
- A subset of files may have been replaced.
- The service might fail to start.
- Config might have updated while the binary did not.

Use transaction logs, backup files, or isolated release directories to recover. Never return a host to the load balancer just because the package command exited; verify application health.

## 12. Security, Drift, and Fleet Governance

### 12.1. Machine Replacement Reduces Accumulated Drift

Long-running machines accumulate:

- Manually installed packages.
- Directly edited configs.
- Unmanaged temporary files.
- Divergent agent versions.
- Stale certificates or credentials.
- Non-baseline kernels/modules.

Launching machines from standard images eliminates historical divergence. However, if the image pipeline itself lacks controls, flaws can replicate across the entire fleet.

### 12.2. In-Place Updates Require Host State Inventory

Before updating, inventory should know:

- OS version and patch level.
- Current package versions.
- Application version.
- Config revision.
- Disk usage.
- Service health.
- Agent version.
- Pool/zone membership.

Configuration management should detect drift and enforce a consistent desired state. Avoid ad-hoc manual package installs scattered across the fleet.

### 12.3. Supply Chain and Artifact Verification

Both methods require:

- Artifacts from trusted registries/repositories.
- Checksum or signature verification.
- SBOM/provenance if required by policy.
- Dependency scanning.
- Image/package retention.
- Build metadata.
- Audit logs of who promoted which artifact.

Machine images are also artifacts that must be signed/scanned and versioned. In-place packages must likewise be verified before installation.

### 12.4. Access Control and Secrets

Never embed shared SSH private keys inside images. Use instance roles, short-lived credentials, workload identities, or secret managers. For in-place updates, host management agents need least-privilege permissions to install packages and restart services.

Update commands should not run with broader privileges than needed. Logs must redact secrets and avoid printing sensitive environment files.

## 13. Comparing Downtime, Resources, and Risk

### 13.1. Downtime

Machine replacement can achieve zero downtime with fleet overlap, load balancers, and sufficient capacity. However, with a single VM or full-fleet Recreate, downtime occurs during provisioning and warm-up.

In-place updates reduce the number of VMs created, though the application usually must restart. Updating hosts in batches while retaining sufficient capacity keeps the service available. On a single machine, restarting the application still causes downtime.

### 13.2. Resources

Machine replacement requires overlap resources for old and new machines, plus image storage, snapshots, IPs, and quotas. Blue-Green can nearly double compute while retaining both fleets.

In-place updates typically reuse existing compute, requiring staging space for packages, disk headroom, caches, and maintenance time. Updating all hosts simultaneously slashes serving capacity.

### 13.3. Risk

Machine replacement curbs drift and aids reproducibility, yet requires verifying bootstrap, identity, networking, disks, and data migration. In-place updates alter infrastructure less, yet risk host inconsistency and make rollback reliant on package/data compatibility.

| Risk | Full Machine Replacement | In-Place Application Update |
|---|---|---|
| Bad image/package | Can spread to many new VMs | Can spread across a batch of hosts |
| Bootstrap failure | Instance fails to finish startup | Minimal new bootstrap; update script may fail |
| Config drift | Lower with standardized image/config pipelines | Higher if hosts have edit histories |
| Local state loss | High unless state is externalized | Lower since disks remain, though packages can change formats |
| Rollback | Route to old fleet or recreate from old image | Downgrade package or switch release directory |
| Capacity | Requires surge/overlap | Requires enough capacity while hosts drain |
| Host inconsistency | Low when sharing the same image | Can be high if updates are uneven |

## 14. Choosing a Method Based on Context

### 14.1. Prefer Machine Replacement When

- The application is stateless or state is externalized.
- VMs can be recreated quickly.
- Autoscaling groups/instance templates are managed as code.
- Uniform OS baselines and packages are required.
- The fleet is large and replaceable in batches.
- Reducing drift and manual host edits is a priority.
- Capacity exists to run overlap.

### 14.2. Prefer In-Place Updates When

- Hosts have sticky identities or attached hardware hard to swap.
- VM provisioning takes too long.
- Package updates are small and compatible.
- Local state must be preserved in place.
- Quotas cannot support fleet overlap.
- Host-level configuration management and rollback tooling are mature.
- Individual hosts can drain without starving capacity.

### 14.3. Considering Hybrid Approaches

Use machine replacement for base OS/runtimes and in-place updates for low-risk configs or packages within short maintenance windows. However, if frequent package updates cause hosts to drift from the golden image, rebuild images periodically to return the fleet to baseline.

A common pattern:

- Build new images weekly or for critical security patches.
- Deploy new application artifacts at release cadence.
- Use batched in-place package updates for minor changes.
- Periodically replace the entire fleet with standardized images.
- Use drift detection to catch machines diverging from baseline.

Hybrid models require clear sources of truth for OS, packages, configs, and applications. Otherwise, image pipelines and configuration management can overwrite one another.

## 15. Safe Machine Replacement Runbook

Before starting:

- Identify release ID, image version, and target fleet.
- Check capacity, quotas, subnet IPs, and load balancer limits.
- Verify image scans, signatures, and startup scripts.
- Verify config/secret references.
- Verify schema, session, and local state compatibility.
- Confirm the old fleet retains capacity for rollback.
- Prepare dashboards, alerts, and rollback owner.

During replacement:

1. Provision a batch of new instances.
2. Wait for OS and application health.
3. Run synthetic tests.
4. Register targets and wait for healthy.
5. Shift traffic by weight or batch.
6. Monitor error rates, latency, CPU, memory, and dependencies.
7. Drain old instances.
8. Terminate old instances only after draining completes.
9. Repeat.

On failure:

- Pause instance refresh or subsequent batches.
- Route traffic back to the old fleet if compatible.
- Retain new instances to collect evidence.
- Inspect bootstrap, image, and configuration.
- Do not delete the old fleet until the rollback window closes.

## 16. Safe In-Place Application Update Runbook

Before starting:

- Identify package version and checksum/signature.
- Check OS/package dependencies.
- Verify rollback package or release directory exists.
- Check disk space.
- Check service health and host capacity.
- Verify data/config compatibility.
- Define batch and concurrency limits.

For each host:

1. Drain the host from the load balancer.
2. Wait for in-flight requests/connections.
3. Download the package and verify the artifact.
4. Install into a new release directory or controlled package transaction.
5. Apply compatible configuration updates.
6. Restart/reload the service.
7. Wait for readiness and run smoke tests.
8. Verify package/application version.
9. Re-enable the host.
10. Observe metrics before advancing to the next batch.

On failure:

- Keep the host drained.
- Collect package manager and application logs.
- Switch back to the old release directory/package version if data compatibility permits.
- Restart and verify health.
- If recovery fails, replace the host from a standard image or isolate it for investigation.

## 17. Lab Exercise: Comparing VM Replacement and In-Place Updates

### Objective

Deploy a 6-VM `orders-api` fleet using both methods: replacing VMs from a new image and updating application packages on existing VMs. Learners must measure duration, capacity, downtime, uniformity, and rollback capability.

### Preparation

- Test VM/cloud environment or local VM lab.
- 6 instances running `orders-api` V1.
- Load balancer or reverse proxy.
- Image V1 and Image V2.
- Package V1 and Package V2.
- Configuration management tool.
- Health endpoint and synthetic requests.
- Dashboards or logs per host/version.
- A shared database with a schema compatible with both versions.

### Scenario A — Machine Replacement

1. Build Image V2 containing OS baseline, runtime, and application V2.
2. Scan and test the image.
3. Provision 2 new VMs from Image V2.
4. Load configs/secrets and wait for startup.
5. Run health and synthetic tests.
6. Register new VMs in the load balancer.
7. Shift traffic from 2 V1 VMs to the 2 V2 VMs.
8. Drain and terminate the 2 V1 VMs.
9. Repeat in batches until the fleet runs V2.
10. Record total duration, peak capacity, and any errors.

### Scenario B — In-Place Application Update

1. Retain the 6 V1 VMs.
2. Prepare Package V2 and checksum.
3. Select a batch of 2 hosts.
4. Drain each batch from the load balancer.
5. Install Package V2 and restart the application.
6. Wait for health and smoke tests.
7. Re-enable the hosts.
8. Observe metrics before the next batch.
9. Repeat until the entire fleet runs V2.
10. Record update duration, failed hosts, and package states.

### Scenario C — Rollback

For machine replacement:

1. Retain the old fleet or old image during the rollback window.
2. Simulate rising error rates on V2.
3. Shift traffic back to V1 if the old fleet remains healthy.
4. If the old fleet was deleted, recreate from Image V1.
5. Verify data/session compatibility.

For in-place update:

1. Simulate Package V2 failing Readiness.
2. Keep hosts drained.
3. Switch symlink or reinstall Package V1.
4. Restart and verify health.
5. If package downgrade is unsafe, isolate hosts and replace them with VMs from Image V1.

### Results Table

| Metric | Machine Replacement | In-Place Update |
|---|---|---|
| Preparation time |  |  |
| Time per batch |  |  |
| Total rollout duration |  |  |
| Peak compute capacity |  |  |
| Failed hosts/instances |  |  |
| Failed requests during rollout |  |  |
| Rollback duration |  |  |
| Post-rollout host drift |  |  |
| Local state/session impact |  |  |

### Analysis Questions

- Why does machine replacement standardize a fleet more easily?
- When does in-place update have advantages in time or resources?
- If a new VM boots successfully but the application is not Ready, may it enter the load balancer?
- Why retain the old fleet during the rollback window?
- If an in-place update fails mid-package transaction, what state should the host stay in?
- How should local disks, sessions, and job checkpoints be handled when replacing VMs?
- Why does rolling back an old image not guarantee the database reverted?
- When should rolling replacement be preferred over blue-green?
- How can host drift be detected between batches?
- How can periodic image rebuilds be combined with in-place updates?

### Completion Criteria

- Accurately explain the unit of change for both methods.
- Verify images or packages before deployment.
- Establish a batch strategy and capacity plan.
- Properly execute health checks and load balancer draining.
- Measure downtime/request errors and rollout duration.
- Handle local state/sessions and database compatibility.
- Demonstrate rollback for both methods.
- Provide evidence of image/package versions on every host.
- Produce a comparison report and recommendation backed by lab data.

## 18. Selection and Operations Checklist

- [ ] Clearly distinguish whether the change is an application package, OS patch, or full VM.
- [ ] Identify sources of truth for images, packages, configs, and secrets.
- [ ] Machine images have versions/digests and metadata.
- [ ] Images contain no secrets.
- [ ] Bootstrap scripts are idempotent and bounded by timeouts.
- [ ] Application packages are signed or checksum-verified.
- [ ] Version and config inventory exists for every host.
- [ ] Batch sizes reflect remaining capacity.
- [ ] Surge/quota/IP/load balancer capacity exists for VM replacement.
- [ ] Load balancer drain runs before restarting the application.
- [ ] New targets are healthy before shifting traffic.
- [ ] Slow start/weight controls are configured if needed.
- [ ] Local state is externalized or covered by a migration plan.
- [ ] Databases/events/sessions remain compatible during the rollback window.
- [ ] Old images/packages are retained per retention policy.
- [ ] Appropriate rollback routes, instances, and packages/configs are ready.
- [ ] Health, smoke, and business verifications are in place.
- [ ] Drift detection and emergency change auditing exist.
- [ ] Runbook exists to halt rollout when gates fail.
- [ ] Criteria exist to close the rollback window and clean up old resources.

## 19. Self-Assessment

Learners complete this lesson when they can choose the right approach based on application state, VM characteristics, local data, capacity, and recovery requirements. Learners must be able to describe every step from artifact preparation, machine updates, traffic shifting, and health checks to rollback.

**Mistakes to avoid:** calling every VM change an in-place application update; baking secrets into images; terminating the old fleet before the new fleet is healthy; updating all hosts at once; restarting the application before draining; assuming package rollback reverses data migrations; and letting machine images and configuration management manage the same component without a clear source of truth.

The ultimate outcome is the ability to distinguish and operate both deployment models: replacing machines from standardized images to curb drift and boost reproducibility, or updating packages on existing machines to leverage a running fleet. Both demand reliable artifacts, controlled batching, health gates, state management, and a rehearsed recovery plan.
