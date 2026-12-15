# Managing Security Updates and Infrastructure Dependencies

Keycloak is a central component of an identity system, yet its security does not depend solely on the server version. Reverse proxies, operating systems, container images, databases, caches, certificates, secret stores, and external integrations together form the login and authorization path. A patch achieves its goal only when it reaches every running instance, keeps required flows working, and leaves no legacy nodes out of control.

In the **Production Hardening** chapter, this lesson establishes a process for managing security updates across Keycloak and infrastructure dependencies. The scope is centralized identity platform administration generally, without diving into Java/Spring coding or manually swapping individual framework libraries.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Identify which components belong within the update scope of a Keycloak deployment.
- Evaluate advisories against actual artifacts, impact conditions, and exposure.
- Select supported upgrade paths and deployment strategies.
- Prepare test suites covering OIDC/SAML, MFA, sessions, and external integrations.
- Plan appropriate backup/restore procedures when database schemas change.
- Verify that the entire environment runs the approved artifact and monitor post-update results.

This is a repeatable process across many update cycles, not a static list of "latest versions." Supported versions, compatibility matrices, and patch contents must be verified at execution time.

## 2. Update Scope Is Broader Than the Keycloak Server

| Component group | Examples | Risk if overlooked |
|---|---|---|
| Keycloak distribution | Release build, bundled providers, enabled features | Retains bugs in identity flows or request handling |
| Custom artifacts | Themes, providers, entrypoints, build configs | Incompatible patches or stale dependencies remain |
| Container / OS / runtime | Base image, added packages, nodes/VMs | Base-layer vulnerabilities and build-vs-runtime drift |
| Network edge | Ingress, reverse proxy, load balancer, WAF | Misconfigured TLS, headers, routing, or access controls |
| State storage | Database, external cache if any, supported drivers | Compatibility errors, migration failures, or outages |
| Trust & secrets | CA bundles, certificates, secret stores, credential issuers | Broken TLS connections or unmanaged credentials |
| Orchestration infrastructure | Kubernetes/Operator, service discovery, DNS, time sync | Bad rollouts, failing probes, or auth clock skew |
| Federated systems | LDAP, SMTP, external IdPs, OIDC/SAML apps | Dependent flows break even though Keycloak started |
| Admin tooling | Automation calling Admin API, client libraries, deploy pipelines | Permission or API changes break admin tasks |

Not every component must be updated inside the exact same window. Understand dependency relationships and compatibility ordering, then break changes into verifiable, recoverable units.

For vendor-operated services, internal teams still must track maintenance schedules, supported protocols, certificate changes, and coordination responsibilities. Lacking direct patch access does not place a dependency outside inventory.

## 3. Start with an Inventory Verifiable Against Reality

An inventory record should link a deployment to:

- Keycloak version and distribution.
- Image tag and digest, or installer package checksum.
- Build recipe, config revision, and list of custom artifacts.
- Active features, build options, and providers.
- Operator version and update mechanism if used.
- Database engine/version and cache architecture.
- Proxies, TLS termination modes, CAs, and related certificates.
- Realms/tenants, integration flows, and critical applications.
- Owners, environment, support lifecycle, and recovery procedures.

Never put secrets or private keys into the inventory. Use secret identifiers, reference paths, or managed versions per permitted access levels.

### Distinguish Desired Version from Running Version

A manifest updated with a new image does not prove every Pod has been replaced. A tag can shift to different contents over time; a VM might still run a process from an old directory.

Track at least two states:

```text
Desired state:
    approved release + digest + configuration

Actual state:
    which artifact each instance is running,
    when it was started,
    whether old out-of-pool or standby nodes remain
```

For images, pin version alongside a verified digest:

```text
quay.io/keycloak/keycloak:<approved-version>@sha256:<verified-digest>
```

This is an identifier template, not a verbatim runnable image reference. Pinning digests makes artifacts reproducible; a workflow is still required to advance digests as patches are approved. Freezing artifacts forever is not update management.

## 4. Gather Information from Authoritative Sources

Sources to track include project or distribution-vendor advisories, release notes, upgrade guides, and infrastructure vendor bulletins. For upstream Keycloak, use official security advisories and release policies to determine patch scope and release branches. [Keycloak Security Advisories](https://github.com/keycloak/keycloak/security/advisories), [Keycloak Release Policy](https://github.com/keycloak/keycloak/blob/main/RELEASES.md).

A CVE may directly concern Keycloak or an underlying component inside the image. Scanners are useful for discovery, yet conclusions must tie to the exact artifact, package, and distribution.

Scenarios to distinguish:

| Finding | How to evaluate |
|---|---|
| Advisory names exact version and component in use | Determine exposure conditions, patch, and deployment scope |
| Scanner identifies package by name/version | Cross-check actual package, provenance, and backported patches if any |
| Version resembles upstream yet is a vendor distribution | Consult that vendor's corresponding advisory |
| Component absent from runtime artifact | Document evidence rather than concluding from one dependency name alone |
| Affected feature is disabled | Verify actual runtime conditions and whether that code path can be reached or enabled |
| End-of-life branch | Plan migration to a supported branch; do not wait for patches that will not arrive |

Never mark something "not affected" simply because a single test request showed no error. Nor should scanner finding counts serve as the sole measure of risk.

### Artifact-Bound SBOMs

If an SBOM exists, store it alongside the built artifact's digest or checksum. An SBOM from another source branch or an earlier image does not accurately describe what is running.

When adding packages, providers, or debug tools into an image, update the inventory and scan the final artifact. A patched official Keycloak base does not guarantee organization-added customizations are patched.

## 5. Prioritize by Impact and Reachability

An assessment must answer:

1. Which artifacts in the environment are affected?
2. Is the related component or feature used?
3. Who can reach the exploit path: Internet, registered clients, realm admins, or internal networks?
4. What is the potential impact: auth bypass, privilege escalation, secret disclosure, SSRF, DoS, or data impact?
5. Are there signs of exploitation or advisories demanding urgent action?
6. Which mitigations truly apply within the current architecture?
7. Which version holds the fix and what compatibility requirements apply?

Internal prioritization can combine vendor severity with exposure and system criticality. Remediation SLAs must follow agreed organizational policy rather than one universal number across all CVEs.

| Illustrative scenario | Handling direction |
|---|---|
| Publicly reachable, high impact, patch available | Prepare urgent update with focused tests and temporary mitigations |
| Affects only a safely disableable feature | Apply verified mitigation, schedule patch, set exception expiry |
| Applicability still undetermined | Assign investigator and deadline; do not close finding yet |
| Requires upgrading database or provider first | Plan upgrade sequence and shrink exposure meanwhile |
| Evidence confirms specific artifact unaffected | Record rationale, scope, and review triggers |

Temporary mitigations must have an owner, expiration date, and verification evidence. Never let a "mitigated" label become an excuse to postpone patching indefinitely.

## 6. Choose the Target Release and Upgrade Path

Read release notes and upgrade guides across the entire version span traversed. A security change may tighten validation, admin permissions, or protocol behavior, causing previously invalid configs to be rejected. Keycloak notes in its release policy that critical bug/security fixes may affect compatibility. [Keycloak — Release versioning](https://github.com/keycloak/keycloak/blob/main/RELEASES.md).

Never assume bumping only a patch number leaves every behavior unchanged. Nor assume every component must jump to the newest release simultaneously. The target release must contain the needed fix, remain supported, and sit on an evaluated upgrade path.

### Minimum Compatibility Matrix

| Component pair | What to confirm |
|---|---|
| Keycloak ↔ database | Supported engine/version matrix, migrations, and connection behavior |
| Keycloak ↔ external cache | Supported version and cluster model if using external caching |
| Keycloak ↔ custom providers/themes | Config, runtime, and post-upgrade behavior compatibility |
| Keycloak ↔ Operator | Version, CRDs, update strategy, and Operator permissions |
| Keycloak ↔ applications | Active OIDC/SAML, logout, token exchange, or used features |
| OS/image ↔ TLS/DNS | CAs, algorithms, resolvers, and connection policies remain valid |
| Proxy ↔ Keycloak | Forwarded headers, trusted proxies, hostname, paths, and request limits |

Keycloak publishes supported databases and restrictions on swapping bundled drivers. Never manually replace internal distribution dependencies just to quiet scanner alerts if doing so falls outside supported configurations. [Keycloak — Supported databases and drivers](https://www.keycloak.org/server/db).

For third-party providers, identify who supplies updates and test evidence for the target version. If no compatible version exists yet, treat it as a managed dependency rather than an ignorable rollout detail.

## 7. Build Artifacts Once and Promote the Exact Artifact Across Environments

An artifact pipeline can look like:

```text
Approved Keycloak source + build config + providers/themes
    → controlled build
    → verify provenance/checksums and scan final artifact
    → attach digest, SBOM, and test results
    → test environment
    → staging
    → production using the exact same artifact
```

Keycloak supports building custom images and running the optimized build step during image creation. Providers must be added at the right stage of the build pipeline. [Keycloak — Running in a container](https://www.keycloak.org/server/containers).

Never rebuild a separate artifact for production and assume it matches what was tested just because the same source tag was used. Base images, fetched dependencies, or build options may have shifted.

Essential checks include:

- Artifact source matches the selected project or vendor.
- Checksums/digests match approved builds; signatures/provenance verified if provided by the pipeline.
- No environment secrets embedded in layers, build logs, or metadata.
- Build options, features, and providers match the deployment.
- Container entrypoint forwards stop signals cleanly to Keycloak.
- Previous artifacts remain archived per recovery policy with proper access control.

Never hot-patch running containers as a long-term patching strategy. That creates drift, hinders reproducibility, and disappears the moment a Pod recreates.

## 8. Prepare Recovery Data Before Schema Changes

Upgrading Keycloak can modify the database schema when the new version starts. Keycloak does not support rolling back database changes automatically; returning to a prior version after schema migration requires a corresponding installation and database recovery plan. [Keycloak — Preparing for an upgrade](https://www.keycloak.org/docs/latest/upgrading/).

Before the update window, verify:

| Item | Question to answer |
|---|---|
| Database backup | Is it consistent, complete, and restorable with database tools? |
| Old artifact | Are the exact running image/package, providers, and themes preserved? |
| Configuration | Are config revisions and secret references matched to restore time? |
| Keys/certs/secrets | Are provisioning sources and access rights intact during restore? |
| Recovery time | Measured in drills rather than merely estimated? |
| Post-backup data | Is data loss in that window acceptable and how will it be reconciled? |

Realm exports can be useful for certain purposes, yet should not replace database backups and full-system recovery plans. Check exported data scope, consistency, and states not preserved.

### Reverting the Image Alone Is Not Guaranteed Valid Rollback

If new nodes already migrated the database, starting the old image against the same database is not safe by default. Recovery scenarios must restore compatible state, control remaining running nodes, and confirm two version groups are not concurrently writing outside supported models.

Restoring a database to an earlier point can also lose new users, password changes, client configs, or permission edits made after the backup. Define RPO, decide whether writes must pause, and plan reconciliation; never treat backups as consequence-free undo buttons.

## 9. Choose Rolling or Recreate Based on Compatibility Evidence

Not every Keycloak update supports mixing old and new nodes concurrently. Rolling capability depends on version, configuration, providers, features, and upgrade path.

Current documentation provides the `update-compatibility` tool to generate metadata from the old deployment and check it against the new deployment. Even versions supporting rolling patch updates have specific conditions; rely on tool output and documentation for the exact release. [Keycloak — Checking update compatibility](https://www.keycloak.org/server/update-compatibility).

Example commands on the respective artifacts:

```bash
# Run on old version with full old deployment configuration.
bin/kc.sh update-compatibility metadata --file=/secure/update/previous.json

# Run on new version with full intended new deployment configuration.
bin/kc.sh update-compatibility check --file=/secure/update/previous.json
```

Commands require accurate config sources, environment variables, and build/runtime options. Missing settings can yield results not reflecting the real deployment. Depending on artifact, the command may also interact with build steps if not run in the right optimized mode; execute inside tooling environments prepared for verification.

Do not parse internal metadata structures as a stable API. Rely on the tool's output contract and exit codes per version docs; protect the metadata file appropriately as it may reveal configuration details.

| Strategy | When to consider | Core conditions |
|---|---|---|
| Rolling | Changes support mixed-version coexistence | Sufficient replicas/capacity, readiness, draining, and genuine compatibility |
| Recreate | Incompatible changes between old/new nodes | Stop all old nodes before starting the new deployment per guide |
| Blue/green or canary | When data architecture and protocols permit | Never infer safety solely from separate Deployments or hostnames |

A canary sharing a database with the old version can still migrate the database or alter shared state. Two Deployment objects do not isolate data risk automatically. Safe canaries require supported models or isolated test data.

### When Using the Operator

The Keycloak Operator supports update strategies and automated compatibility checks in supported versions. `Auto` can choose rolling or recreate based on compatibility checks; forcing a strategy manually shifts that decision responsibility to operators. Load balancer readiness and graceful shutdown still must function properly. [Keycloak Operator — Rolling updates](https://www.keycloak.org/operator/rolling-updates).

Never force rolling updates solely to avoid downtime if the upgrade does not support mixed nodes. The goal is preserving authentication and data correctness while minimizing disruption within architectural bounds.

## 10. Test Suites Must Track Active Identity Flows

Test environments should mirror production in compatibility-relevant traits: database engine, proxy/TLS, features, providers, realm structure, and needed topology. Test data must be protected or synthesized appropriately; never copy production secrets and user data casually.

| Test group | Examples to verify |
|---|---|
| OIDC login | Authorization Code with active protections, callbacks, and code exchange |
| Tokens | Issuer, audience, algorithms, claims/roles, and API validation |
| Sessions | Existing sessions, refresh tokens, logout, timeouts, and offline access if used |
| MFA / passwordless | OTP, WebAuthn/passkeys, or deployed step-up flows |
| Identity brokering | Broker login, token endpoint, UserInfo/JWKS, and account linking |
| SAML | Login, signatures, metadata, logout, and active bindings |
| User federation | LDAP binds, searches, syncs, and required attribute rules |
| Authorization | Realm/client roles, groups, composites, and critical business policies |
| Admin automation | Creating/updating clients or users via real tooling |
| Operations | Health, metrics, logs, backups, graceful shutdown, and routing |

Do not test only the login page or newly minted tokens. Updates can affect existing sessions, refresh calls, privileged accounts, or rarely used yet critical SAML flows.

### Test Intentional Security Behavior Changes

If an advisory notes certain inputs are now rejected, test both rejected inputs and valid flows. If an automation job lacks permissions under tightened policies, fix the permission model intentionally rather than granting broad admin rights just to turn tests green.

Never run exploits from unverified sources against production to "confirm the patch." Use defensive checks or safe reproduction inside controlled test environments matching the advisory.

### Capacity and Timing Tests

Measure startup/migration times, resource usage, token issuance latency, error rates, and database connections. For rolling updates, confirm the cluster retains enough capacity while one node is out and stabilizes between steps.

Changes in hashing, validation, or caching can shift processing costs. Use baseline metrics to distinguish intentional changes from unexpected regressions.

## 11. Deployment Runbooks Need Clear Stop Conditions

A runbook can be structured in stages:

1. Confirm artifact, advisories, compatibility matrix, and test results.
2. Check production baseline, capacity, and dependency health.
3. Complete backups and verify recovery readiness.
4. Freeze concurrent changes and communicate expected impact scope.
5. Execute the determined rolling/recreate strategy.
6. Wait for readiness, verify flows, and monitor before proceeding.
7. Confirm all instances moved to the target version.
8. Monitor post-update and close the change with evidence.

Define stop triggers upfront, for example:

| Signal | Potential decision needed |
|---|---|
| Migration error or exceeding time window | Halt further rollout; assess data state and recovery options |
| New node fails readiness or fails to join cluster | Do not replace remaining nodes |
| Critical flow fails | Stop rollout expansion and investigate with evidence |
| Error rate / latency exceeds threshold | Hold current state, shed load, or restore per runbook |
| Cannot verify required backup | Do not begin steps that can irreversibly alter data |

A passing startup probe is insufficient for receiving traffic. Readiness and functional checks are required. When draining a node, load balancers must stop sending new requests and allow drain/graceful shutdown per deployment support.

Avoid changing database schemas, network topology, and token policies simultaneously unless justified and tested together. Reducing independent variables per rollout clarifies root causes and recovery scope.

## 12. Managing Updates for Infrastructure Dependencies

### Database and Cache

Verify supported matrices before and after changes. Determine whether a dependency must upgrade before Keycloak or holds an overlap window allowing stepped updates.

Database patches may involve failovers or restarts. Re-test TLS connections, pool limits, and reconnect times. For caches/clusters, verify inter-node connectivity, discovery, and effects of version or network policy changes.

### Proxies, DNS, and Certificates

An ingress update can alter forwarded-header handling, source IPs, timeouts, or rewrites. A new CA bundle might drop an old CA; a new certificate might omit SANs used by collectors or backends.

Re-test discovery URLs, issuer, callbacks, origins, backend TLS, and management paths. For DNS, review caching, TTLs, failover, and hostname-based egress allowlists.

### OS and Nodes

Node maintenance can evict instances, shift source IPs, or cause Pod downtime. Maintenance plans need sufficient capacity and distribution alongside platform disruption budgets and drain policies.

Never assume a completed node update means every container updated, or vice versa. The two layers have separate inventories and evidence.

### Certificates, Secrets, and Federated Systems

Certificate renewals or secret rotations can affect connectivity even without changing binaries. Record effective times, overlap windows, reload mechanisms, and provisioning sources for each instance.

Coordinate update schedules with LDAP, SMTP, and external IdPs. Test new vendor TLS/protocol requirements in staging or via agreed verification methods instead of waiting for the first failed user login.

## 13. When Urgent Patching Meets Unready Dependencies

An emergency update still needs an exact artifact, an accountable owner, focused tests, and a recovery plan. Steps may be streamlined, yet never skip checking database state or mixed-version compatibility.

Temporary mitigations can include restricting access paths, disabling non-essential features named in the advisory, limiting configuration editors, or tightening egress. Effectiveness must match the real exploit path.

Never lower baseline defenses to mask compatibility bugs: disabling TLS verification, skipping audience/signature checks, opening proxy trust globally, or granting broad admin privileges can introduce worse risks.

If deferring an update is unavoidable, document:

- Why the update cannot proceed yet and which dependency blocks it.
- Impact scope and exposure assessment.
- Temporary mitigations and verification evidence.
- Owner, expiration date, and criteria to end the exception.
- Monitoring for shifts in exposure conditions.

Exceptions must be re-evaluated whenever opening endpoints, enabling features, or changing admin rights. What previously mitigated risk may fail after another change.

## 14. Confirm Completion Using Running State

Post-rollout, reconcile actual inventory against the target artifact across all instances, standby replicas, and relevant environments. Inspect registries, manifests, and running processes to ensure schedulers do not recreate an old node from stale configs.

Completion evidence should include:

| Evidence | Purpose |
|---|---|
| Digest/checksum and deployment revision | Know the exact running artifact |
| Actual instance/version list | Confirm no unexpected legacy nodes remain |
| Post-rollout test results | Confirm critical flows stay operational |
| Baseline vs. post-change telemetry | Spot regressions or rising errors |
| Scan results on new artifact | Confirm patch or updated finding status |
| Migration/rollout logs and exception decisions | Grounds for investigation and auditing |
| Retention window for old backups/artifacts | Scoped recovery and data governance |

Do not rely solely on a finding vanishing from a dashboard. The scanner might not have re-run, the target might no longer be collected, or the finding might have been suppressed. Know which change fixed the flaw and which artifact contains it.

Monitoring windows must span different cycle lengths: refresh tokens, long sessions, sync jobs, rotations, or infrequent integrations. Base observation windows on actual functionality rather than concluding immediately after one successful login.

## 15. Sustaining Long-Term Update Operations

An update program can be managed using metrics such as:

- Time from receiving an advisory to determining impact scope.
- Time to deploy fixes by internal priority tier.
- Number of deployments/instances still running non-baseline artifacts.
- Number of overdue exceptions and components nearing end-of-support.
- Deployment success rate and drill-verified recovery times.
- Percentage of artifacts with complete inventories, provenance, and test evidence.

Metrics should drive backlog burn-down, not encourage closing findings without proof. Periodically rehearse upgrades and restores in representative environments so procedures do not exist only on paper.

Effective security update management is a loop: know what you run, determine what must change, test compatible combinations, deploy via runbooks, and verify across every instance. When Keycloak and its dependencies are managed as one picture, the identity platform can absorb patches steadily while preserving correctness across logins, authorization, and data.