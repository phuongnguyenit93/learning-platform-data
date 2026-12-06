# Retaining Packages, Configurations, and Resources Needed for Rollbackable Versions

Rollback can only be executed if the team still retains all the components required to run the previous version again. Having an old image in a container registry is rarely sufficient: deployment manifests may have changed, old configurations may have been overwritten, secrets or certificates may have expired, IAM roles may have been revoked, network routes may have been deleted, database schemas may have advanced, or external dependencies may no longer be compatible.

Therefore, rollback capability must be prepared throughout the release lifecycle. Teams must retain immutable artifacts, versioned configurations, appropriate references to secrets and certificates, deployment manifests, required dependencies, and resources that must remain intact during the rollback window. These components must be linked into a traceable, verifiable release record.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, rollback readiness is a property of the deployment process. A release is only genuinely rollbackable when the team can pinpoint the exact previous version, restore the right configurations and resources, verify data compatibility, and shift traffic back to that version within accepted RTO and risk limits.

## 1. Rollback Requires More Than an Old Image

Suppose the `orders-api` application version 5.2 fails after rollout. The team wants to revert to 5.1. The 5.1 container image still exists, but during the release of 5.2, other changes occurred:

- Helm values were edited directly and the previous revision no longer exists.
- Database connection secrets were rotated.
- The old ServiceAccount was deleted.
- A NetworkPolicy now only allows the new version to call dependencies.
- The database added columns and another migration altered data semantics.
- The load balancer removed the old backend.
- The registry applied a lifecycle policy deleting images not recently tagged.

Simply changing the image tag back to 5.1 may leave the old version unable to start or serve requests.

A complete rollback may require retaining:

- Built and verified artifacts.
- Digests, source commits, build metadata, and signatures.
- Manifests, charts, package dependencies, and deployment revisions.
- Environment-specific runtime configurations.
- References to required secrets, certificates, and identities.
- Compatible network policies, routing, service accounts, and permissions.
- Infrastructure resources on which the old version depends.
- Database, event, and API compatibility.
- Release records and rollback test evidence.

Not every component must be kept forever. They must be retained long enough, with proper access permissions, and be restorable within the committed rollback timeframe.

## 2. Distinguishing Rollback, Rollforward, and Restore

These three operations are related but serve different purposes:

- **Rollback:** returning a service to a previously known-stable release.
- **Rollforward:** deploying a new release or hotfix to fix errors in the current state.
- **Restore:** recovering data or resources from a backup/snapshot to a saved state.

Rollback typically swaps artifacts, configurations, or traffic back to a previous version. It does not automatically reverse committed data changes. Restore can return data to an earlier point in time but risks losing transactions created after the backup timestamp. Rollforward is often appropriate when schemas or data have progressed to a state the old version no longer supports.

Teams need to define criteria for choosing each option upfront. If new code has a bug while the schema remains compatible, artifact rollback can be fast and safe. If a migration broke compatibility with old code, rollforward may be the lower-risk choice.

## 3. Defining the Rollback Window

The rollback window is the duration during which the organization commits to being able to revert to a previous release using a tested procedure.

This timeframe should be based on:

- Time to detect errors post-deploy.
- Time needed to assess and approve a rollback.
- Time to restore artifacts, configs, and resources.
- Processing time for in-flight jobs, queues, or transactions.
- Compatibility window for database schemas and message formats.
- Lifespan of tokens, certificates, and credentials.
- Duration for retaining old backends, capacity, and routing.
- RTO, RPO, and business impact severity.

One service might set a 24-hour rollback window, while a system with weekly batch jobs requires a longer period to verify infrequent flows. Do not pick a retention period based solely on registry storage capacity or tool defaults.

The rollback window must also have a clear end time. Past that point, the team can proceed with contract migrations, revoke old identities, and clean up unneeded resources. If a rollback is needed outside the window, the process can transition to rollforward or controlled data recovery.

## 4. Creating an Immutable Release Record

Each release should have a record fully describing the components needed to reproduce or revert to that version. The record should be immutable after release, or any edits should produce a new audited revision.

Typical information includes:

| Category | Information to Store |
|---|---|
| Source Code | Commit SHA, repository, and source revision |
| Artifact | Image/package digest, registry path, architecture |
| Build | Build ID, toolchain, dependency lockfile |
| Integrity | Signature, provenance, and verification results |
| Deployment | Manifest, chart version, rendered config revision |
| Runtime Config | Config bundle ID and environment revision |
| Secrets | Secret reference and version ID, never plaintext |
| Identity | ServiceAccount, workload identity, and role revision |
| Network | NetworkPolicy, route, gateway, and policy revision |
| Data | Schema version, migration ID, and compatibility notes |
| Dependencies | API contracts, message schemas, and dependency versions |
| Operations | Release time, rollout plan, health checks, and rollback procedure |

The release record should link to dashboards, incidents, approvals, and deployment IDs. When an incident occurs, on-call responders must be able to look up the exact components used by the previous release.

## 5. Keeping Artifacts Immutable and Identified by Digest

Released artifacts must retain their exact contents. Never overwrite an old image or package with new build contents even when reusing the same tag.

Tags such as **stable**, **latest**, or **production** can be moved. Therefore, tags are helpful for humans but insufficient for pinpointing an exact artifact. Store immutable digests, such as the SHA-256 of an OCI image or package.

A release record might record:

~~~yaml
release:
  service: orders-api
  version: "5.1.0"
  image: registry.example.com/commerce/orders-api
  digest: "sha256:0123456789abcdef..."
  source_commit: "7b31c9a"
  chart_version: "3.8.2"
~~~

This is an illustrative example; digests must come from the actual registry. When rolling back, the pipeline should pull the artifact by the digest recorded in the release record, verify signatures and provenance, and then deploy.

Do not rebuild an old source commit to replace an already-released artifact if the goal is to restore the exact version that previously ran. Toolchains, base images, dependency repositories, or build environments may have changed, causing the new artifact to differ from the prior one.

## 6. Storing Complete OCI Artifacts and Package Dependencies

An image may reference multiple layers and manifests. In some formats, charts, signatures, SBOMs, and provenance are also stored as related OCI artifacts.

When setting retention policies, verify that the registry keeps all required objects:

- Image manifest and all referenced layers.
- Multi-architecture manifests if workloads run across multiple node types.
- Helm charts or OCI chart artifacts.
- Signatures and attestations.
- SBOMs and provenance.
- Package dependencies or build bundles if reproduction is required.
- Metadata linking the release to its digest.

Do not retain only tags while deleting underlying layers or related artifacts. Registry garbage collection may purge unreferenced data if retention policies do not protect releases that must be kept.

Across multiple registries or regions, verify whether artifacts have been fully replicated. A digest may exist in the primary registry but be missing from a failover region during an emergency rollback.

## 7. Designing Artifact Retention Policies

Retention policies must protect currently running releases and releases still within the rollback window. A reference policy:

- Retain the current production release.
- Retain at least one or more prior stable releases per rollback requirements.
- Retain releases currently in canary or verification stages.
- Retain releases flagged for incident investigation or legal hold per policy.
- Purge expired releases only when no deployments, rollback plans, or dependencies reference them.
- Verify signatures, SBOMs, and provenance remain retrievable.

Example retention matrix:

| Artifact Type | Reference Policy |
|---|---|
| Production current | Retain throughout operational lifetime |
| Release in rollback window | Protected from garbage collection |
| Most recent stable releases | Retain per approved count/duration |
| Unfinished canary | Retain until release decision completes |
| Experimental builds | Short retention per policy |
| Security-revoked artifact | Quarantine, block deployment, and preserve investigation metadata |
| End-of-life artifact | Delete after verifying zero remaining references |

Specific durations must reflect RTO/RPO, cost, compliance retention rules, and service criticality.

## 8. Protecting Artifacts Against Accidental Deletion or Replacement

Rollback artifacts can be lost due to lifecycle rules, manual actions, overly broad registry permissions, or garbage collection.

Protective measures:

- Use a dedicated repository or namespace for production releases.
- Enable immutability if supported by the registry.
- Restrict delete and overwrite permissions.
- Use retention locks or protected release tags where appropriate.
- Maintain audit logs for pull, push, delete, and policy changes.
- Alert when artifacts in the rollback set approach expiration.
- Verify registry replication and pull capability from target environments.
- Test pulling with the exact identity the rollback pipeline will use.

Do not grant production artifact deletion rights to every build pipeline. Build jobs generally only need permission to push new artifacts; cleanup jobs should have separate permissions, clear policies, and must not delete protected releases.

## 9. Retaining Manifests and Deployment Packages by Revision

An application artifact is insufficient without the manifest describing how to run it. Retain components such as:

- Kubernetes Deployment, Service, Ingress/Gateway, and HPA.
- Helm charts and environment-specific values.
- Kustomize bases and overlays.
- Terraform or IaC modules/versions if rollback depends on infrastructure.
- Container commands, ports, probes, and security contexts.
- Resource requests/limits.
- ConfigMaps or non-sensitive runtime configurations.
- Network policies and policy references.
- Deployment strategies, surge/unavailable settings.
- Feature flag defaults or release configurations.

Manifests should be stored by commit/release revision. Avoid keeping only the current file in the main branch, as contents may have changed over subsequent releases.

For templates, retain both sources and rendering details: tool versions, values, variable mappings, and applied outputs. Keeping only templates without environment values may make it impossible to recreate the old release's configuration.

## 10. Retaining Environment-Specific Runtime Configurations

The same artifact may run in staging and production with different configurations. During rollback, restore the exact configuration for the environment being recovered.

Configurations to consider:

- Dependency endpoints and hostnames.
- Timeouts, retries, and connection pools.
- Feature flags and rollout percentages.
- Queue/topic names.
- Cache namespaces and TTLs.
- Database schema/connection settings.
- Resource limits and autoscaling thresholds.
- Logging, tracing, and sampling settings.
- Routing, host/path rules, and traffic weights.
- Security parameters and trust configurations.

Store config revisions or bundle IDs rather than relying on values sitting in a tool's UI. Every configuration change should create a traceable, restorable revision.

Do not copy production configs verbatim to other environments if they contain inappropriate endpoints, secret references, or permissions. Rollback must select the revision matching the target environment.

## 11. Secrets and Credentials: Preserving Usability Without Arbitrary Plaintext

Old application versions may depend on different secrets or credentials than the new version. If a secret is deleted immediately after rotation, rollback can fail even if images and manifests remain intact.

Record:

- Secret manager path or secret identifier.
- Version ID used by the release.
- Creation and expiration timestamps.
- Workload identities permitted to read the secret.
- Rotation and revocation procedures.
- Overlap policy during the rollback window.

Never store plaintext secrets in Git, release bundles, images, or logs. Keep metadata and references to the secret manager; retaining old versions must comply with security policies and expiration limits.

If an old credential is suspected of compromise, revoke it per incident response. Do not keep a compromised credential active merely for rollback convenience. In that case, prepare the old release to use a new identity/credential or switch to rollforward.

## 12. Certificates, Trust Bundles, and Validity Periods

An old version may require specific certificates or trust chains to call dependencies. Certificates may expire during the rollback window or be revoked when a new version is released.

Check:

- Do certificates remain valid throughout the entire rollback window?
- Does the server still trust the CA or client certificate of the old version?
- Are SANs, hostnames, issuers, and chains still valid?
- Are mTLS identities mapped to the correct principals?
- Do old and new trust bundles have an overlap period?
- Could revocation procedures cause the old version to lose connectivity?

Do not keep old private keys longer than policy allows. Certificate references and trust metadata can be retained, but revoked or expired credentials cannot be treated as usable rollback resources.

## 13. Retaining Identities and Network Permissions During the Rollback Window

The previous version may use a different ServiceAccount, IAM role, or network path than the new version. If the team revokes old permissions immediately upon a successful new rollout, code rollback may restore a version that lacks access rights.

During the rollback window, maintain:

- Identities or federation mechanisms required by the previous version.
- Role assignments and policies on target services.
- Required NetworkPolicies, firewall rules, or security groups.
- Compatible DNS/service discovery and endpoints.
- Certificate trust and mTLS mappings.
- Read permissions for appropriate configurations or secret versions.

Retaining old permissions must be time-bounded and monitored. If an old permission poses a security risk, consider updating the old version to use the new identity or accepting rollforward instead of keeping a dangerous permission alive.

## 14. Retaining Infrastructure Resources Needed by the Previous Version

A release may depend on resources outside the artifact:

- Load balancer backends or target groups.
- Routes, DNS records, and gateway listeners.
- Services, endpoints, or service discovery registrations.
- Queues, topics, subscriptions, and dead-letter queues.
- Cache clusters or namespaces.
- Database users, schemas, views, and stored procedures.
- Persistent volumes, snapshots, and storage classes.
- Secrets, certificates, and identity bindings.
- Autoscalers, node pools, and resource quotas.
- External service accounts or vendor integrations.

Not all resources need duplication. However, if a resource is deleted or altered incompatibly, the old version may fail to start.

Classify resources as:

- **Shared:** used concurrently by multiple versions; must remain stable and compatible.
- **Versioned:** exists per release or workload version.
- **Ephemeral:** can be quickly recreated from manifests.
- **Stateful:** holds data or state that must be protected.
- **External:** managed by other systems or vendors.

Each group has distinct retention and cleanup policies.

## 15. Database Schemas and Data Determine Rollback Viability

An old image may fail to run against a new schema. This is one of the most common reasons code rollbacks fail.

Examples:

- The new version renames a column still queried by old code.
- A migration drops an old column or constraint.
- New enum values are written that old code cannot handle.
- Data is encoded in a new format.
- A new transaction creates records the old version does not understand.
- Stored procedures or views changed their contracts.

The expand-and-contract strategy helps maintain compatibility over a period:

1. Expand: add new columns/tables while keeping old structures.
2. Deploy code compatible with both old and new states.
3. Backfill and switch reads/writes in a controlled manner.
4. Maintain compatibility during the rollback window.
5. Contract or drop old structures only after rollback is no longer needed.

If a compatibility-breaking migration has already run, code rollback may be unsafe. The team must evaluate rollforward, compensating migrations, or data recovery under a separate plan.

Do not automatically run down migrations simply because of a deployment rollback. DDL and committed data may not be safely reversible.

## 16. Maintaining API, Event, and Message Compatibility

The previous version may depend on contracts of other services or old message schemas.

Maintain compatibility for:

- API endpoints, methods, and response shapes.
- Event schemas and field semantics.
- Queues/topics and consumer groups.
- Retry, dead-letter, and ordering behaviors.
- Authentication mechanisms and authorization scopes.
- Protocol versions and TLS requirements.

Within the rollback window, old consumers may need to process messages created by new producers. New producers should preserve compatibility or use clear versioning strategies. If the new version emits incompatible events, reverting to old consumers may cause messages to be rejected or misprocessed.

Check queue backlogs and in-flight messages before switching versions. Rolling back consumers should not lose offsets or replay unintended side effects.

## 17. Retaining Capacity and Traffic Paths to Revert

Rollback is not only the ability to pull an image. The previous version must have enough resources and traffic paths to serve requests after switching back.

Consider:

- Node capacity and resource quotas.
- Replica counts and autoscaling configurations.
- Load balancer targets or backends.
- Ingress/Gateway routes and TLS listeners.
- DNS records and TTLs.
- Service mesh destinations/subsets.
- Connection draining and readiness.
- Rate limits, concurrency limits, and circuit breaker policies.
- Cache warm-up or connection pool initialization.

If the old version was scaled to 0 or its backend deleted, restart time may exceed RTO. If capacity was reallocated to other workloads, rollback may lack sufficient resources.

Keeping all old capacity running is not always required. However, you must know which resources can be recreated within RTO and which must be kept warm.

## 18. Versioning Routing and Traffic Policies

Some releases shift routing in steps: 100/0, 90/10, 50/50, then 0/100. If routing configs store only current state, the team may not know which values to restore during rollback.

Record:

- Backend/version mappings.
- Phased traffic weights.
- Host/path routing rules.
- Header/cookie-based routing.
- Health checks and readiness policies.
- Session affinity.
- Connection draining settings.
- DNS records and TTLs.
- Service mesh subsets and destination rules.
- Traffic-related feature flags.

Rollback needs a known routing state, not guesswork. Where DNS is used, account for propagation and resolver caching; changing records does not switch all clients instantaneously.

## 19. Retaining Feature Flags and Rollout Configurations

An old version may not understand a new feature flag or may assume a flag always holds a certain value.

Release records should capture:

- Flag keys and revisions.
- Environment-specific values.
- Targeting rules and cohorts.
- Default values when the provider fails.
- Kill switch states.
- Which flags were enabled after code deployment.
- Change timestamps and approvers.

When rolling back code, determine which flags must be turned off, which must remain on to protect data, and which are supported by the old version. Do not blindly reset all flags to false; some flags control safety guards or correctness.

Disabling a flag does not undo data or side effects already produced. If a flag triggered migrations or new data writes, assess compatibility before reverting to old code.

## 20. Dependencies and Toolchains Also Require Controlled Retention

An artifact may depend on specific packages, base images, runtimes, or plugins. If rebuilt or launched in a fresh environment where dependencies are missing, rollback may fail to reproduce prior behavior.

Store or pin:

- Lockfiles and dependency versions.
- Base image digests.
- Runtime versions.
- Helm charts and chart dependencies.
- IaC provider/module versions.
- Migration tool versions.
- Build toolchains and compilers.
- Sidecar/proxy versions when they affect contracts.
- Runtime configuration schemas.

Not every dependency must be mirrored forever. Identify which dependencies are required to run the existing artifact, which are only needed for rebuilding, and which might be yanked by vendors.

If an artifact is self-contained with all runtime dependencies, retaining the entire build environment may be unnecessary. Still, keep provenance and metadata for investigation, verification, and reproduction when needed.

## 21. Ensuring Artifacts and Configs Are Accessible During Primary Outages

Rollbacks often happen during production incidents. If the registry, Git server, secret manager, or control plane is also degraded, recovery can be blocked.

Evaluate control-plane dependencies:

- Is the registry available in the target deployment region?
- Are release manifests accessible from a backup copy?
- Does the Git revision have a mirror or archive?
- Does the secret manager respond during regional outages?
- Is the identity used to pull artifacts still valid?
- Does the rollback pipeline depend on a failing control plane?
- Is a minimal runbook or release bundle stored in a fallback location?

Copies of release metadata and artifacts can be stored in a backup registry or independent storage per recovery requirements. Copies must have verified digests and signatures, with equivalent access controls.

## 22. Rollback Workflow Using Saved Releases

A rollback workflow may include:

1. Identify the current release and the stable release to revert to.
2. Read the target version's immutable release record.
3. Verify the artifact digest, signature, and provenance.
4. Verify the environment-specific config revision.
5. Check that secrets, certificates, identities, and network policies remain valid.
6. Check database schema, data, and message compatibility.
7. Verify infrastructure resources, capacity, and routing readiness.
8. Select rollback scope: code, config, traffic, or related components.
9. Deploy using a safe strategy and monitor health.
10. Shift traffic once readiness and smoke tests pass.
11. Monitor SLIs/SLOs and business outcomes.
12. Document remaining side effects, items needing reconciliation, and final decisions.

If preflight checks fail, do not proceed simply because the old image exists. Determine whether dependencies can be restored or whether to rollforward.

~~~mermaid
flowchart TD
    A["Incident: need to revert to previous release"] --> B["Read release record and rollback target"]
    B --> C["Verify artifact digest, signature"]
    C --> D["Restore config and dependency references"]
    D --> E["Check identity, network, data compatibility"]
    E --> F{"Preflight passed?"}
    F -->|No| G["Evaluate rollforward or separate recovery"]
    F -->|Yes| H["Deploy previous version"]
    H --> I["Readiness and smoke tests"]
    I --> J{"Health and business guardrails pass?"}
    J -->|No| G
    J -->|Yes| K["Shift traffic and monitor"]
    K --> L["Record outcome, side effects, and incident"]
~~~

## 23. Preflight Checks Before Starting Rollback

A preflight checklist prevents shifting traffic to an old version unable to serve it.

Verify:

- Artifact exists in the target registry and can be pulled.
- Digest matches the release record.
- Signatures and provenance are valid.
- Charts, manifests, and values are complete.
- Config revision matches the target environment.
- Secret references exist and workloads have read permissions.
- Certificates are valid and trust chains hold.
- Identities and role assignments remain valid.
- Network policies and routing allow the old version.
- Database schema and data are compatible.
- API/event contracts still support old consumers.
- Capacity, quotas, and backends are ready.
- Feature flags hold appropriate values.
- A plan exists for in-flight jobs, queues, and connections.
- Decision-makers and post-rollback observers are assigned.

Automate preflight checks as much as possible. Conditions that cannot be automated require explicit manual verification steps.

## 24. Periodic Rollback Testing

A release bundle may appear complete yet remain unusable when needed. Only drills confirm the process works under realistic conditions.

Test types:

- **Artifact retrieval test:** pull old releases by digest using the rollback identity.
- **Configuration restore test:** re-render manifests and configs from old revisions.
- **Dependency test:** verify secrets, certificates, IAM, and network flows.
- **Compatibility test:** run old code against current schemas and messages.
- **Traffic test:** restore backends and routes in a test environment.
- **Rollback drill:** redeploy the previous release and run smoke tests.
- **Registry recovery test:** verify artifacts can be fetched from failover regions.
- **Retention test:** confirm releases inside the rollback window are not cleaned up.
- **Timing test:** measure actual recovery time against RTO.

Rehearse in staging or a production-equivalent recovery environment. If testing in production is necessary, ensure appropriate scope, approvals, and stop conditions.

## 25. Protecting Retention and Cleanup Workflows

Too-short retention destroys rollback capability; infinite retention drives up costs and keeps risky artifacts or credentials around.

A cleanup process should:

1. Identify releases past their rollback window.
2. Check whether the release is still referenced by production or recovery environments.
3. Check for any open incidents, legal holds, or investigations.
4. Verify the replacement release has been confirmed stable.
5. Delete artifacts and metadata per policy.
6. Avoid automatically deleting secrets or certificates while valid consumers remain.
7. Write audit records and report outcomes.

Cleanup must be idempotent and support dry-run or preview where tooling allows. Never rely on the `latest` tag or recent push timestamps to decide which releases to keep.

## 26. Managing Artifacts with Security Vulnerabilities

An old release may be functionally stable while containing a disclosed security vulnerability. Keeping an artifact in a registry does not imply unconditional permission to redeploy it.

Maintain artifact security statuses:

- Approved for rollback.
- Restricted — requires approval.
- Quarantined — deployment prohibited.
- Revoked — signature or provenance no longer trusted.
- Retired — end of lifecycle.

If an old release is quarantined, rollback pipelines must block deployment or enforce a controlled exception workflow. Usually, rolling forward to a new patch is preferable to reverting to an artifact with known risks.

Do not delete all evidence of a revoked artifact if needed for audits or investigations. Retain metadata and digests in an audit store while blocking pulls/deployments from production registries.

## 27. Example: Rolling Back orders-api from 5.2 to 5.1

Suppose version 5.2 causes checkout error rates to spike. The team decides to revert to 5.1.

The release record for 5.1 holds:

- Signed image digest.
- Helm chart and production values.
- Config revision 184.
- Secret references with permitted versions.
- Old workload identity and IAM role.
- NetworkPolicy for `inventory-service`.
- Database schema compatibility notes.
- Feature flag defaults.
- Traffic routing revision and health checks.

The team verifies:

1. Image 5.1 exists in the registry and its digest matches.
2. Chart and config revision 184 remain accessible.
3. Secret versions are still valid, or compatible replacement credentials exist.
4. Old identity is unrevoked and old network flows remain open.
5. Current schema still supports 5.1 code.
6. New queues and events contain no formats incomprehensible to 5.1 consumers.
7. Old backend has enough capacity for incoming traffic.

The team then deploys 5.1 via a rolling strategy, verifies readiness and smoke tests, and shifts traffic. Had the schema been contracted and 5.1 unable to run, the team would halt rollback and pivot to an evaluated rollforward or recovery migration.

## 28. Example: Rollback Blocked by Revoked Credentials

A new release migrates workloads to a new identity and revokes the old credential immediately after rollout. Later, a code bug requires reverting to the previous version. Old artifacts and manifests remain, but the old code only knows how to use the revoked credential.

Three options exist:

- If the old credential was revoked for operational reasons and remains safe, it may be reissued under an approved, time-bounded process.
- If the old credential was revoked due to compromise, do not restore it. Update the old version to use the new identity or rollforward.
- If two identities can safely coexist during the rollback window, design an overlap period for future releases and revoke only after expiration.

This example shows that keeping old artifacts without preserving compatible authentication and permissions is insufficient for rollback.

## 29. Rollback and Rollforward: Selection Matrix

| Condition | Typically Appropriate Action |
|---|---|
| New code fails; schema and dependencies remain compatible with old release | Roll back code/config per release record |
| New config is wrong, but artifact is healthy | Restore known-good config revision |
| Database schema broke compatibility with old code | Rollforward or controlled recovery migration |
| Old artifact has a critical vulnerability | Rollforward to patched version; do not redeploy blocked artifact |
| Old credential compromised | Revoke, switch to secure identity, and rollforward if needed |
| Traffic partially shifted; old resources intact | Stop rollout, verify state, then roll back routing/code |
| Side effects committed or data altered | Reconcile and compensate separately; do not assume code rollback reverses them |
| Primary registry unreachable, verified replica exists | Restore from backup registry per runbook |
| Release record or config revision unidentifiable | Halt automated actions, investigate, and construct an explicit target state |

Decisions must rest on real compatibility and risk, not merely on whether an old artifact still exists.

## 30. Common Mistakes

**Retaining only image tags.** Tags can move or images can be garbage collected. Retain digests and protect artifacts.

**Rebuilding old source to roll back.** New artifacts may differ due to toolchain or dependency drift. Prefer already-released and verified artifacts.

**Keeping images without manifests.** Losing exact commands, resource limits, probes, charts, or policies needed by the old version.

**Overwriting old configs.** Prevents accurate restoration of runtime behavior. Maintain per-environment config revisions.

**Deleting old secrets and identities right after deploy.** The previous version can no longer authenticate. Provide bounded overlap when safe.

**Revoking old network rules too early.** Rolled-back code may fail to reach dependencies.

**Deleting old backends or capacity.** Rollback misses RTO while recreating resources or waiting for scaling.

**Assuming code rollback reverses databases.** Migrations and committed data require separate planning.

**Keeping compromised credentials to enable rollback.** This poses a security risk; use alternative identities or rollforward.

**Never testing release record restoration.** Discovering during an incident that registries, Git, or secret managers are unreachable.

**Retention too short or too long.** Policies must balance rollback windows, compliance, cost, and security risk.

## 31. Checklist for Maintaining Rollback Readiness

Before and after each release, the team should confirm:

- Does the release record include commit, digest, build ID, and deployment ID?
- Are production artifacts immutable and protected from deletion?
- Are image layers, charts, signatures, SBOMs, and provenance still retrievable?
- Are manifests and environment-rendered configs versioned?
- Do secret references and versions remain valid throughout the rollback window?
- Are certificates, trust bundles, and identities compatible?
- Are IAM/RBAC and NetworkPolicies for the previous version retained when needed?
- Are database schemas and data compatible with old code?
- Do API, event, and message contracts still support old consumers?
- Are routing, backends, DNS, and capacity available or recreatable within RTO?
- Do feature flags and rollout configurations have clear revisions and defaults?
- Have registry mirrors or recovery copies been verified?
- Does the retention policy protect running releases and releases inside the rollback window?
- Does cleanup check references, incident holds, and security status?
- Are quarantined or revoked artifacts blocked from deployment?
- Does rollback preflight automatically verify critical dependencies?
- Did the latest rollback drill meet RTO and health guardrails?
- After rollback or rollforward, have side effects and data been reconciled?

## 32. Connecting Retention to the Release Lifecycle

Rollback capability is established at build time and continues for as long as a release remains supported. Artifacts must be immutable and retrieved by digest; manifests and configurations must be versioned; secrets, certificates, identities, and network policies must remain compatible; database and message contracts must support the previous version within the rollback window; infrastructure resources and traffic paths must be recoverable within RTO.

Retention does not mean keeping everything indefinitely. Teams must protect releases that may still be reverted to, set clear expiration limits, control deletion rights, and check security statuses. Once the rollback window expires, cleanup executes only after confirming no deployments, jobs, incidents, or dependencies still reference the release.

A reliable rollback process starts with a complete release record, runs preflight checks before touching production, deploys the target version, verifies health and business outcomes, and documents remaining side effects. If data, credentials, or dependencies are no longer compatible, rollforward may be the safer choice. Managing artifacts, configurations, and resources together enables rapid recovery decisions while preserving system integrity and security.
