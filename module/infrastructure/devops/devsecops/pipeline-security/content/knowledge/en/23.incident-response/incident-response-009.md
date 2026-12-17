# Checking Systems That Received or Deployed Affected Packages

When a package, container image, or release artifact shows signs of compromise, revoking it from the registry only blocks part of future activity. The artifact may already have been downloaded, replicated to mirrors, cached, installed on servers, embedded into other images, or deployed across multiple environments. A deleted tag does not erase copies residing on runners, clusters, servers, regional registries, or customer systems. Without identifying actual consumers and deployments, an organization may believe an incident is resolved while the affected artifact continues running.

Within **DEVSECOPS_PIPELINE_SECURITY**, investigations must trace artifacts from creation and storage to every destination that received, installed, downloaded, ran, or repackaged them. Distinguish among states: published, pulled, cached, installed, loaded into processes, and actively running. Each state carries different evidence and impact severity. Impact scope must be built from immutable digests, registry/audit logs, deployment records, runtime inventories, and independent sources—never solely from package names, tags, or a single log search.

## 1. Investigation Objectives and Questions to Answer

When an artifact is deemed untrustworthy, the response team must answer:

- Exactly which artifacts are affected? Which package coordinates, versions, digests, image manifests/indexes, or file hashes?
- Which run, workflow, builder, and signer created the artifact?
- To which registry was it published, during what timeframe, and by which principal?
- Which registries, mirrors, proxies, caches, or artifact stores received copies?
- Which pipelines, repositories, runners, jobs, or developers downloaded the artifact?
- Was the artifact installed, embedded into another image, repackaged, or used as a build input?
- Which services, hosts, containers, clusters, functions, edge nodes, or environments deployed that digest?
- Where does the artifact still exist—is it actively running or already replaced?
- Which credentials or resources could have been accessed while the artifact was used?
- What evidence confirms a system is affected or excludes it from scope?
- Where must revocation, quarantine, rebuild, redeployment, or rollback take place?

Investigation outputs must be an auditable list of consumers/deployments, per-item status, supporting evidence, owners, and next actions. Never stop at a vague statement such as "package removed from registry."

## 2. Distinguishing Artifact Consumption States

A system that downloaded an artifact has not necessarily executed it. Conversely, a system without remaining pull logs may still be running a copy pulled earlier.

| State | Meaning | Common Evidence |
|---|---|---|
| Published | Artifact uploaded or released | Registry audits, release events, package digests |
| Replicated | Artifact copied to mirrors/other regions | Replication logs, destination digests |
| Downloaded/Pulled | Client fetched the object | Registry access logs, proxy logs, CI job records |
| Cached | Copy stored in cache/proxy/runner | Cache inventories, object metadata, runner/job evidence |
| Installed | Package installed into an environment | Package manager databases, image layers, deployment manifests |
| Embedded | Artifact incorporated into another package/image | SBOMs, build materials, layer/file inventories |
| Loaded/Executed | Binary, library, or script loaded/run | Runtime telemetry, process/module inventories, EDR |
| Deployed | Artifact deployed to an environment | Deployment controllers, release records, cluster/host state |
| Active | Affected version continues serving or remains invokable | Runtime inventories, workload status, traffic/instance data |
| Removed/Replaced | Artifact removed or replaced | Desired/actual state, package inventories, rollout evidence |

These states can overlap. For instance, an image may be pulled and cached on a node, a container created without yet receiving traffic; or a package installed while the service has not restarted so processes still hold the old library in memory. Reports must state confirmation levels precisely rather than lumping everything into "used."

## 3. Identifying Affected Artifacts by Immutable Identity

Before querying consumers, define the exact set of involved artifacts:

- Package ecosystem, namespace, name, and version.
- Digest of the final package/archive/file.
- OCI image digest of the manifest or index; for multi-architecture images, record mappings to each platform manifest digest.
- Signatures, provenance subjects, and signer identities.
- Source repository, commit SHA, workflow revision, run ID, and attempt.
- Earliest and latest timestamps when the artifact could have been published.
- Tags or aliases that previously pointed to that digest.
- Derived artifacts that may contain affected content.

Do not use tags like `latest`, `stable`, or `release` as sole criteria. Tags can move and current logs may reflect only the new digest. Retrieve tag/manifest history where supported by the registry. For package formats lacking registry digests, hash actual files and cross-reference release metadata.

If an incident involves a dependency, identify the exact package coordinate and version, while also searching for rebuilds, repackages, or vendored copies containing the same code. Package names may differ after embedding into another product; the derived product's overall digest will differ even though the internal component remains affected.

## 4. Establishing the Investigation Timeframe

Set the start boundary using the last evidence confirming the artifact or signing identity was trustworthy, not merely detection time. The end boundary must cover quarantine, revocation, and propagation of changes to mirrors/consumers.

Collect milestones:

- Last time the builder, workflow, or signer was verified clean.
- Artifact creation, signing, publish, and tag change timestamps.
- Earliest pull/download or replication timestamp.
- Incident detection and containment start timestamps.
- Timestamps when registries, mirrors, proxies, and caches stopped serving the artifact.
- Timestamps when related credentials/sessions were revoked.
- Timestamps when each environment completed replacement rollouts.
- Timestamp when runtime inventory confirmed new digests or zero remaining old instances.

Synchronize timestamps across CI, registry, cloud, cluster, and endpoint telemetry. Record timezones, time sources, and clock skew where present. Never deduce event order solely from timestamps originating on a suspected compromised runner; cross-reference with control planes and independent audit logs.

## 5. Building a Consumer and Deployment Graph

Effective investigation links producers, artifacts, storage, consumers, and runtime. Relationships can be represented as:

~~~mermaid
flowchart TD
    A["Source / build run"] --> B["Artifact digest"]
    B --> C["Primary registry"]
    C --> D["Mirror / proxy / cache"]
    C --> E["CI runner / downstream build"]
    D --> F["Cluster / host / function"]
    E --> G["Derived artifact"]
    G --> H["Release registry"]
    H --> I["Deployment controller"]
    I --> J["Runtime instance"]
    B --> K["Customer / external consumer"]
~~~

Each edge needs an evidence source and timestamp. For example, registry audits prove a principal pulled a digest; deployment records prove a controller requested rollout; runtime inventory confirms the actual running digest. A pull log alone does not prove a package was installed, and a desired manifest does not prove rollout finished.

The graph should traverse both directions:

- Upstream to origin: from which package, base image, cache, or source was a derived artifact built?
- Downstream to consumers: where was the digest downloaded, copied, installed, deployed, or distributed?

When an artifact is embedded across multiple products, query by component/package metadata and SBOMs to locate derived artifacts—not solely the original digest.

## 6. Data Sources to Collect

No single system captures an artifact's entire lifecycle. Combine multiple sources:

| Source | Data to Retrieve | Limitations to Note |
|---|---|---|
| Primary registry | Push, pull, digest, tag, principal, delete, retention | Logs may omit full client info or have short retention |
| Registry mirror/replica | Replication, destination digest, sync time | Offline replicas or replication lag may exist |
| Proxy/package manager | Downloads, cache hits, upstreams, package coordinates | Logs may capture requests without tracking installation |
| CI control plane | Runs/jobs, workflows, runners, dependency fetches, artifact handoffs | Does not prove artifacts are still running |
| Build cache | Cache keys, producers, consumers, object versions | Caches may be overwritten or lack metadata |
| Artifact/release store | Uploads, downloads, promotions, retention, and digests | Consumers may have copied artifacts externally |
| Deployment controller | Desired images/packages, rollouts, revisions, environments | Desired state may differ from actual state |
| Cluster/orchestrator | Pods/tasks/replicas, image digests, nodes, and timestamps | Ephemeral workloads may have terminated |
| Host/package inventory | Installed packages, file hashes, service versions | Inventories may lag or miss vendored files |
| EDR/runtime telemetry | Processes, modules, images, file executions, and network | Not all environments have full telemetry |
| Cloud audits | Functions, VMs, images, deployments, and resource changes | Must map resource IDs to real services |
| Customer/download portal | Download events, release channels, versions/digests | May require coordinating with recipients or support channels |

Preserve logs before retention jobs purge them. Record queries, time ranges, sources, collectors, export timestamps, and checksums of evidence bundles. Never edit original logs to normalize them; create separate analysis copies and retain source references.

## 7. Searching Registries, Mirrors, and Proxies

Start from the affected digest:

1. Look up all repositories/package coordinates containing that digest.
2. Retrieve push, pull, retag, copy, delete, and replication history.
3. Identify principals, clients, source IPs, regions, and timestamps where available.
4. List mirrors, proxies, virtual repositories, and registry caches.
5. Check whether the object persists in manifests, retention, backups, or offline replicas.
6. Find other packages/tags that previously pointed to the same digest.
7. Locate related repackages or multi-arch manifests.

Do not assume deleting a tag deletes blobs. Registries may retain shared layers/blobs referenced by other manifests, or cache proxies may keep serving old copies. Quarantine must be enforced via registry/provider mechanisms and re-verified by digest; delete objects only under retention/incident policy after evidence is preserved and dependencies assessed.

If a registry lacks complete pull history, flag the data gap and supplement with proxy logs, firewall/flow logs, CI job logs, endpoint inventories, or runtime telemetry. Never report "no consumers" merely because a registry query returned empty results.

## 8. Searching CI Runners, Downstream Pipelines, and Build Caches

Runners may have downloaded packages for building, testing, or creating derived artifacts. Search by digest/package coordinate, run ID, job ID, repository, and timeframe:

- Dependency downloads and package manager resolution logs.
- Lockfiles, SBOMs, build materials, and build provenance.
- Container base images or image layers used.
- Cache keys, producer runs, and consumer runs.
- Workspaces, artifact handoffs, and uploaded outputs.
- Workflows/actions/plugins that fetched the package or invoked its binaries.
- Runner pools, host IDs, and machine identities that executed jobs.

Distinguish packages merely downloaded for analysis from packages executing lifecycle scripts or binaries. If an affected package could run during install/build, assess the job's privileges at that moment: were secrets exposed, OIDC tokens issued, network egress open, and runners shared?

Caches and workspaces must be treated as independent copy stores. Identify cache objects/versions, namespaces, keys, and consumers; do not merely purge the current key because old objects can persist in backends or other namespaces. When runners are suspected compromised, quarantine or reprovision per runbook; never continue using old workspaces/caches to build trusted artifacts.

## 9. Searching Derived Artifacts and Vendored Dependencies

The original artifact may have been bundled into a larger image, installer, archive, or application. The derived product's overall digest will differ from the original package digest.

Search for relationships:

- Derived image/package SBOMs containing the affected component and version.
- Lockfiles or dependency trees listing that package coordinate.
- Build provenance listing the package as a material.
- Container layers holding the corresponding files or packages.
- Vendor directories, copied source, static libraries, or binaries linked into products.
- Internal packages rebuilt from source or mirrors of the affected dependency.
- Artifacts signed/published after consuming that dependency.

SBOMs may be incomplete or miss renamed/statically embedded components. Combine package inventories, file hashes, source searches, and binary analysis when risk warrants. Document methodology and limitations of findings.

If derived artifacts were published, open a separate investigation track per digest. One compromised component can propagate across many products, release channels, and environments.

## 10. Determining Actual Deployments, Not Just Desired State

Deployment records often store desired images/tags, whereas actual environments may have pulled different digests or retain old instances mid-rollout. Pull state from both control planes and runtimes:

- Deployment/controller revisions and rollout history.
- Pods, tasks, replica sets, VMs, function versions, or workload instances.
- Actual image digests per instance, not just tags.
- Node/host IDs, namespaces, clusters, regions, and environments.
- Instance creation, restart, scale, and termination timestamps.
- Traffic/health status and service routing.
- Desired digest versus actual digest.
- Rollout state, failed replicas, old replicas, and rollback events.

In Kubernetes or similar container platforms, check running containers' `imageID`/digests and rollout history; the spec's `image` field may be a tag. On VMs or package-based hosts, cross-check package databases, file hashes, service binaries, and loaded processes. For serverless, inspect immutable function versions and which versions aliases point to.

Never treat a "complete" rollout as proof all instances were replaced if autoscaling groups, offline nodes, canaries, or secondary regions retain old versions. Verify per cluster/region/replica as well as transient workloads.

## 11. Distinguishing Downloaded, Installed, and Running

Scope reports should use defined statuses:

- **Received:** logs confirm a client or storage downloaded the object.
- **Cached:** evidence shows the object resides in a restorable cache.
- **Installed/Embedded:** package inventories, image layers, or SBOMs show content entered the environment/product.
- **Executed/Loaded:** runtime/EDR/process evidence shows code executed or libraries loaded.
- **Deployed:** deployment controllers or actual runtime confirm active instances use the affected digest/package.
- **Replaced:** actual state confirms a new digest with zero old instances in checked scope.

A package may be downloaded without running; it still requires quarantine to block future use. An installed package before service restart may not have loaded the new binary yet. An image pulled to a node may not have spawned a container. Capturing these distinctions enables accurate containment decisions.

## 12. Handling Missing Logs or Absent Consumer Evidence

Absence of logs does not mean absence of activity. Causes may include:

- Registry pull auditing disabled or retention very short.
- Proxies/caches not forwarding logs centrally.
- Ephemeral runners already destroyed.
- Workloads scaled down or function versions deleted.
- Packages copied through intermediate machines or out-of-band channels.
- Clock skew causing query time windows to miss events.
- Logs tampered with or deleted during the incident.

Assess evidence quality by source, coverage, retention, and tamper resistance. Correlate multiple independent sources to narrow gaps. If you cannot prove an artifact went unused, classify scope as indeterminate and apply containment proportional to risk.

Never extrapolate a "not affected" conclusion from one checked system to all environments. Reports must state which systems were checked, timeframes, data sources, and what remains unverifiable.

## 13. Containment During Investigation

Investigation and containment can proceed in parallel:

1. Block new promotions/publishes/deployments of related digests and packages.
2. Quarantine artifacts in registries/release stores; disable tags or download channels per policy.
3. Stop mirrors/proxies/caches from serving affected objects; verify across every replica.
4. Block CI jobs from restoring affected caches or installing affected dependencies.
5. Isolate runners or hosts showing signs of malicious execution.
6. Revoke credentials if the artifact could have run in jobs with secrets or elevated permissions.
7. Compile a list of deployments needing replacement and assign service/environment owners.
8. Preserve evidence and avoid deleting forensically valuable copies before decisions are made.

Do not merely delete tags or checksum files and consider it blocked. Consumers may access digests directly, layer blobs, mirrors, or local caches. Inspect every distribution path.

## 14. Prioritizing Remediation by State and Impact Severity

Not all consumers carry equal risk. Prioritize based on whether the artifact is running, its permissions, data access, and propagation potential:

| Situation | Attention Level | Recommended Action |
|---|---|---|
| Running in production or holds access to secrets/signing/deploy | Urgent | Contain, identify actual digests, replace/rollback, and inspect credentials |
| Deployed in staging or environments with critical internal connectivity | High | Isolate per policy, replace, and audit access paths |
| Installed/embedded in unreleased derived artifacts | High | Quarantine derived products, rebuild, and re-release |
| Downloaded/cached with no evidence of install or execution | Actionable | Purge/quarantine caches, block restores, and inspect runners |
| Downloadable from registry with no observed consumers | Indeterminate | Block distribution, widen log queries, and record evidence gaps |
| Artifact proven not to contain affected component | Excludable from scope | Save methodology, digests, inventories, and verifier |

Never downgrade priority merely due to lack of observed traffic. Code can run in scheduled jobs, scaling events, restarts, or when feature branches trigger. For runner/build artifacts, execution may already have occurred even without user traffic.

## 15. Replacing or Rolling Back Artifacts in Deployed Environments

When deployments are confirmed affected:

1. Record the actual running digest, instance ID, environment, and timestamp.
2. Select a replacement artifact built from trusted source/materials with fresh digest, provenance, signature, and security gates.
3. Verify approvals for the target digest and environment.
4. Deploy by immutable digest—never use mutable tags.
5. Monitor rollout and verify actual digests across every instance/region.
6. Confirm old workloads stopped, old processes/libraries were replaced, or hosts were reprovisioned where necessary.
7. Write a new deployment record referencing the incident and old/new digests.
8. Lift quarantine or restore traffic only upon incident owner decision.

Rolling back to a prior version is only safe if that version maintains valid provenance, signatures, and policy compliance, was unaffected by the same incident, and remains data/schema compatible. Otherwise, build a new fix from verified sources.

For database migrations or irreversible state changes, coordinate with application owners to execute controlled forward-fix/restore procedures. Never blindly roll back just to bring back an older version.

## 16. Checking Credentials and Data Potentially Accessed

If the artifact executed on a privileged runner, host, or workload, investigation must go beyond whether the package was installed:

- Which secrets/environment variables could processes read?
- Which OIDC tokens or cloud sessions were issued during that window?
- Did the runner hold write permissions to repositories, registries, signing services, or deployment APIs?
- Which cloud metadata, service accounts, or secret mounts could the workload reach?
- Were there unusual outbound connections, API calls, or data accesses?
- Were caches, artifacts, or logs created containing sensitive data?

Revoke/rotate at-risk credentials at the issuer, inspect sessions and audit logs. Deleting token files from a host does not revoke exfiltrated copies. If runners or hosts are no longer trustworthy, follow quarantine/reprovisioning runbooks.

## 17. Evidence Bundles and Chain of Custody

Every consumer/deployment conclusion must reference supporting data. An evidence bundle should contain:

- Incident ID, collector, and timestamp.
- Artifact coordinates, digest, signature, and provenance references.
- Investigation timeframe and timezone.
- Query/source systems, filters, and export results.
- Registry, mirror, proxy, cache, and CI access records.
- Deployment desired/actual state and runtime inventories.
- SBOM/package inventories and derived artifacts.
- Credential/identity audits when access was possible.
- Checksums of evidence files, storage locations, and access controls.
- Conclusions, data limitations, and reviewers.

Keep original logs immutable; analyze copies. Restrict evidence access because logs may contain internal names, customer data, or sensitive metadata. Never place raw secrets in reports. Clearly indicate which sources are independent of suspected runners/hosts and which could have been affected.

## 18. Example Queries and Reconciliation

The examples below are query pseudocode; table names and APIs depend on the platform. The intent is querying by digest and correlating across sources, not running verbatim statements.

~~~sql
-- Registry: find consumers that pulled the affected digest
SELECT principal, client, source_ip, event_time, repository, digest
FROM registry_access_events
WHERE digest = :affected_digest
  AND event_time BETWEEN :start_time AND :containment_time;

-- Deployment: find desired/actual workloads referencing the digest
SELECT environment, cluster, namespace, workload, instance_id,
       desired_digest, actual_digest, observed_at
FROM deployment_inventory
WHERE desired_digest = :affected_digest
   OR actual_digest = :affected_digest;

-- CI: find jobs that downloaded or used the package
SELECT repository_id, workflow_revision, run_id, attempt, job_id,
       runner_id, package_coordinate, package_digest, event_time
FROM ci_dependency_events
WHERE package_digest = :affected_digest
  AND event_time BETWEEN :start_time AND :containment_time;
~~~

Query results are only valid within collected data coverage and system retention. Account for pagination, replicas, regions, timezones, and how registries represent digests. Querying by package coordinate instead of digest may return multiple versions or miss renamed copies.

## 19. Example Consumer and Deployment Tracking Table

During an incident, maintain a table with owners and statuses:

| Consumer/Resource | Evidence Source | Verification Status | Action/Owner |
|---|---|---|---|
| Primary registry | Digest-based push/pull audits | Principals and timestamps identified | Quarantine object / registry owner |
| Regional mirror | Replication events and destination digests | Awaiting reconciliation of offline replica | Block sync / platform owner |
| CI runner pool | Dependency events and cache inventory | Downloaded; execution needs verification | Purge cache, inspect runners / CI owner |
| Downstream build | Provenance and SBOM of derived artifact | Contains affected component | Rebuild / service owner |
| Production cluster | Actual image digest and rollout history | Running affected digest | Replace/rollback / SRE owner |
| Customer download | Portal logs and support confirmation | Incomplete coverage | Disable channel, coordinate notices / release owner |

Statuses such as "awaiting reconciliation" or "insufficient logs" must remain until evidence resolves them. Never mark clean simply to close an incident.

## 20. Impact Scope Closure Criteria

Only conclude a system has been addressed when:

- Affected digests are identified along with related tag/manifest history.
- Registries, mirrors, proxies, caches, and artifact stores in scope are checked.
- Downstream pipelines and derived artifacts are reviewed by dependencies/materials.
- Deployment desired/actual states are reconciled across every environment/region.
- Old instances are stopped or replaced; zero unverified workloads remain in defined scope.
- At-risk credentials/sessions are revoked/rotated and audit logs reviewed.
- Replacement artifacts carry valid digests, provenance, signatures, SBOMs, and gate results.
- External consumers/customers are evaluated or have a coordination plan.
- Telemetry gaps, retention limits, and inaccessible systems are explicitly documented.
- Incident owner and reviewer accept remaining scope.

You cannot prove "no consumers" if registries lack pull logs and supplementary sources are absent. In that case, conclude scope as indeterminate, document assumptions, and designate a risk owner.

## 21. Prevention for Future Investigations

To accelerate future tracing:

- Use immutable digests in promotion and deployment records.
- Enable registry auditing for push, pull, retag, delete, and replication.
- Collect logs from proxies/caches and retain producer/consumer metadata.
- Bind run ID, attempt, repository ID, workflow revision, and builder identity into provenance.
- Store SBOMs for final artifacts and link components to digests.
- Maintain runtime/cluster/host inventories by actual digest.
- Ship deployment events and registry events to an independent logging system.
- Configure retention long enough for incident investigations.
- Track caches, mirrors, and derived artifacts as distinct consumers.
- Test reverse-lookup capability from CVE/package to service, deployment, and owner.
- Record owners and contacts for every registry, runner pool, cluster, and release channel.

## 22. Checklist for Checking Systems That Received or Deployed Affected Packages

- [ ] Affected artifacts are identified by package coordinate and immutable digest.
- [ ] Investigation timeframe is anchored on last-known-good and containment timestamps.
- [ ] Primary registries, mirrors, proxies, replicas, and backups are inspected.
- [ ] Pull/download/cache events are queried by digest and principal.
- [ ] CI runners, downstream workflows, build caches, and workspaces are inspected.
- [ ] Derived artifacts, vendored dependencies, image layers, and nested packages are reviewed.
- [ ] Deployment desired state and actual runtime digests are reconciled.
- [ ] Instances, clusters, regions, hosts, functions, and transient workloads are accounted for.
- [ ] Downloaded, cached, installed, embedded, executed, and active states are distinguished.
- [ ] Credentials, tokens, sessions, and potentially accessed resources are assessed.
- [ ] Affected artifacts are quarantined/blocked across all distribution paths.
- [ ] Replacement artifacts are built, scanned, signed, and verified by new digest.
- [ ] Rollouts/redeploys/rollbacks are confirmed by actual state, not solely job success.
- [ ] Evidence bundles include queries, sources, timestamps, checksums, owners, and data limitations.
- [ ] Log gaps or indeterminate consumers are explicitly documented with a risk owner.
- [ ] Incident closes only after scope, credentials, deployments, and recovery are reviewed.

## Conclusion

Revoking an artifact from a registry does not prove all copies disappeared or all workloads were replaced. Investigations must trace digests across registries, mirrors, proxies, caches, runners, downstream builds, derived artifacts, and deployment runtimes. Distinguish downloaded, installed, embedded, executed, and active states; reconcile desired state against actual digests on every instance. Where logs are missing, document limitations and never infer a system is clean. Containment must block all distribution channels, quarantine related copies, assess potentially accessed credentials, and deploy verified replacement artifacts. Close an incident only with evidence for checked scope, confirmed actual state, and risk-owner sign-off on any remaining gaps.
