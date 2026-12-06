# Designing Quarantine and Handling for Suspected Artifacts While Preserving Investigability

## 1. Objective: Block Artifact Usage While Preserving Evidence

A suspected artifact may be an upstream package containing malware, a substituted container image, an accidentally released internal binary, or a file flagged for a checksum/provenance mismatch. Reacting hastily by deleting it immediately can destroy evidence of origin, publisher, timestamps, content, and systems that already downloaded the artifact.

This lesson belongs to the **Supply Chain** chapter of the Sonatype Nexus Repository operations module. The objective is to establish a handling procedure to:

- Prevent CI/CD, developers, and deployment environments from continuing to download or use suspected artifacts.
- Preserve bytes, metadata, checksums, audit logs, and build traces for investigation.
- Determine whether the artifact came from an upstream proxy or was published to a hosted repository.
- Trace pipelines, images, releases, and systems that may have consumed the artifact.
- Release, replace, or delete the artifact only after authorization from the security/incident owner.
- Restore safe release flows and document handling decisions.

**Handling depends on where the artifact resides.** Repository Firewall quarantine protects proxy download flows when policies are configured at the proxy stage. Internal artifacts published to hosted repositories require dedicated isolation using permissions, endpoints, group membership, and pipeline controls. Never assume enabling Firewall quarantine on a proxy automatically isolates artifacts already published to hosted repositories.

> **Response Principle:** Contain first, preserve evidence, investigate, decide, and only then remediate. Every artifact state transition must record an accountable owner, timestamp, rationale, and before/after evidence.

## 2. Classify the Incident Before Acting

Not every alert carries the same severity. First record what triggered suspicion and the type of data source involved.

| Scenario | Example | Risk to Evaluate |
|---|---|---|
| Malware or malicious behavior | Repository Firewall flags `Security-Malicious` | Malicious code execution in build/runtime |
| Integrity mismatch | SHA-256/digest differs from release manifest | Artifact substituted or mispublished |
| Unknown provenance | Missing commit/build attestation, unfamiliar publisher | Origin cannot be established |
| Critical vulnerability | Package has an exploitable CVE | Exploitation via dependency/runtime |
| License/policy violation | Component unapproved by organization | Legal/policy risk |
| Package typosquatting/confusion | Name resembles a legitimate package | Developers pull the wrong dependency |
| Bundled secret | Token/private key inside archive or image layer | Credential exposure and lateral movement |
| Wrong-environment publish | Snapshot/dev artifact appears in release | Uncontrolled quality/release governance |

Preliminary classification:

- **Confirmed malicious:** credible evidence of malware or malicious behavior.
- **Suspected:** anomalous indicators, not yet concluded.
- **Policy blocked:** violates policy, though not necessarily malware.
- **Integrity/provenance failure:** cannot prove the artifact matches the built/approved release.
- **False positive/accepted risk:** reviewed with a conditional acceptance decision.

Never downgrade an alert simply because the component downloads cleanly or its current checksum matches a checksum provided by the same untrusted source.

## 3. Understanding Where Artifacts Live in Nexus

### 3.1. Proxy Repository

Proxies retrieve components from remote repositories and cache content on demand. Repository Firewall can audit components when requested by developers/builds; if the policy action at the proxy stage is **FAIL**, violating components can be quarantined and blocked from download through that proxy.

This is a control point before dependencies enter builds. However, proxy quarantine does not purge copies already downloaded into:

- CI workspaces or dependency caches.
- Local Maven repositories, npm caches, Gradle caches, or package-manager caches.
- Docker daemon/containerd image stores.
- Packaged build artifacts or release bundles.
- Developer workstations, test environments, or runtime deployments.

If a component was downloaded before detection, distributed copies must also be addressed.

### 3.2. Hosted Repository

Hosted repositories store components/images/files published by the organization. Isolation measures may include:

- Removing the repository from group endpoints used by consumers.
- Revoking read/download permissions for roles outside incident response.
- Suspending publisher credentials or pipelines producing further releases.
- Using a restricted-access hosted/evidence endpoint to preserve evidence.
- Blocking promotion/copying into release repositories until a decision is made.

Do not rely on Repository Firewall proxy quarantine to automatically block artifacts in hosted repositories. Check direct access to the hosted repository and every group containing it.

### 3.3. Group Repository

Groups expose unified endpoints. An artifact may remain accessible through a group even after operators adjust a different member URL. During containment:

1. Find all groups containing the relevant hosted/proxy member.
2. Inspect member order and endpoints used by consumers.
3. Remove or alter routes/group membership per change process.
4. Test both direct repository URLs and group URLs using a consumer account.
5. Verify legacy endpoints, mirrors, reverse proxies, and caches no longer serve the content.

Never remove an artifact from one group and conclude all access paths are blocked.

## 4. End-to-End Response Workflow

~~~mermaid
flowchart TD
  A["Alert / suspected artifact report"] --> B["Log incident and assign owner"]
  B --> C["Identify format, repository, path, digest"]
  C --> D["Preserve evidence before making changes"]
  D --> E["Contain: block publishing and downloads"]
  E --> F["Hunt consumers/builds/deployments that used it"]
  F --> G["Analyze origin, hashes, logs, and provenance"]
  G --> H{"Security owner decision"}
  H -->|False positive / approved| I["Controlled release, record rationale"]
  H -->|Valid artifact but wrong build| J["Replace with verified release"]
  H -->|Malicious / untrusted| K["Retain evidence, then remove per incident plan"]
  I --> L["Monitor and close incident"]
  J --> L
  K --> L
~~~

Phases do not always complete in a single pass. In severe incidents, the incident commander may order containment before evidence collection finishes; in that case, document which evidence faces loss and why an emergency change was made.

## 5. Step 1 — Open Incident and Scope Impact

Create an incident record before modifying repositories, unless emergency action is necessary to limit damage.

Record at minimum:

| Field | Content |
|---|---|
| Incident ID | Internal incident identifier |
| Detected time | Detection timestamp with timezone |
| Reporter/source | Person, system, or dashboard raising the alert |
| Severity/status | Severity level and current state |
| Artifact identity | Format, name, version, path, tag, or digest |
| Repository | Hosted/proxy/group, repository name, and endpoint |
| Indicator | Malware name, CVE, hash mismatch, secret fingerprint, or policy |
| First known time | Earliest known existence/download timestamp |
| Incident owner | Decision maker for containment/remediation |
| Evidence location | Access-restricted evidence storage location |

Do not scope solely by name and version. Two artifacts sharing a name/version can hold different bytes. For containers, record the manifest digest, platform-specific manifest digests, and image tag. For archives, record the SHA-256 of the exact downloaded bytes. For Maven/npm, record package/version coordinates and hashes per asset where possible.

## 6. Step 2 — Preserve Evidence Before Making Changes

### 6.1. Minimum Evidence Package

Before deleting, moving, redeploying, invalidating caches, or changing group configurations, retain:

- Artifact bytes or forensically preserved evidence copies.
- SHA-256/SHA-512 computed directly from captured bytes.
- Component coordinates, repository/path, version, tag, and digest.
- Nexus Browse/API metadata and asset identifiers.
- Publisher identity, CI job/run ID, source commit, and build timestamp.
- Request/audit logs, reverse proxy logs, and firewall/quarantine events.
- Repository configuration snapshot: type, remote URL, group members, policies, and permissions.
- Capture timestamp, operator, tools, and tool versions.
- Decisions/changes executed prior to opening the incident.

When chain of custody is required, hash the evidence bundle itself and keep a read-only copy in a security-managed evidence store.

### 6.2. Nexus Audit Logs

Nexus Audit capability records events when users or internal processes alter configurations or add/delete assets/components. Sonatype documentation places the audit log at:

~~~text
<data-dir>/log/audit/audit.log
~~~

Logs rotate daily and are retained up to 90 days per current Auditing documentation. Because retention is bounded, export relevant logs promptly to a SIEM/evidence store per organizational procedures. Never assume logs remain intact if an incident is discovered months later.

Look for relevant events:

- Users/service accounts that uploaded or deleted components.
- Changes to repository configurations, group members, or privileges.
- Changes to capability/quarantine settings.
- When the artifact appeared or was replaced.
- Initiator IP/host and `nodeId` in multi-node deployments.

Never edit original audit log files. If extracting subsets, preserve originals untouched and analyze copies.

### 6.3. Preserving Artifacts Without Corrupting Metadata

Never delete blobs directly via the filesystem or edit the database. Nexus blob storage and metadata are coupled; manual edits risk inconsistency and destroy evidence.

Use Sonatype-supported backup/snapshot methods for your version/deployment. If exporting files for analysis, download via an authorized endpoint, record response/timestamp/identity, and hash immediately upon capture. Keep read-only evidence copies separate from analyst working copies.

### 6.4. Evidence Manifest Example

~~~yaml
incidentEvidence:
  incidentId: "SEC-2026-0042"
  artifact:
    format: "docker"
    repository: "docker-hosted"
    name: "team-a/payment-api"
    tag: "4.8.1"
    digest: "sha256:FULL_MANIFEST_DIGEST"
  capture:
    capturedAt: "2026-11-30T10:15:00+07:00"
    capturedBy: "security-response"
    sourceEndpoint: "registry.example.org:18443"
    sha256: "ACTUAL_SHA256_OF_EXPORTED_FILE"
  provenance:
    publisher: "ci-release-account"
    pipelineRun: "release-84271"
    sourceCommit: "FULL_COMMIT_SHA"
  evidence:
    - "artifact.bin"
    - "audit.log.export"
    - "repository-config.json"
  custody:
    evidenceStore: "SECURE_EVIDENCE_LOCATION"
    readOnly: true
~~~

This is an internal record template, not a Nexus API schema. Never put secrets, tokens, or private keys inside evidence manifests. Container manifest digests and SHA-256 hashes of exported files are hashes at different layers; label each value accurately.

## 7. Step 3 — Containment for Proxies and Repository Firewall

### 7.1. Repository Firewall Quarantine

Repository Firewall can quarantine components when a policy violation action is set to **FAIL at the PROXY stage**. Quarantined components cannot be downloaded through the proxy repository; builds receive errors with details and links to the component/quarantine view.

Configuration/verification workflow:

1. Identify which proxy repositories are bound to IQ Server/Repository Firewall integration.
2. Check applied policies and actions at the Proxy stage.
3. Confirm policies have action `FAIL` for the violation types to block.
4. Confirm the `Audit and Quarantine` capability is enabled on the repository.
5. Check the dashboard/repository results to see whether the component is currently quarantined or only flagged with a violation.
6. Test with a policy-violating lab component in a safe environment.
7. Confirm consumers cannot download the component while quarantined.

Quarantine is a policy decision per repository/proxy stage. A violating component whose action is only `WARN` or `NO ACTION` can still be downloaded.

### 7.2. Never Disable Quarantine to "Fix" a Build

Sonatype warns that disabling quarantine can release currently quarantined components, making them downloadable through the proxy. Re-enabling quarantine afterward does not automatically re-quarantine previously released components; only new components are evaluated after re-enabling.

Therefore:

- Never disable the entire capability just to push one pipeline through.
- Never remove the `FAIL` action without a formal risk acceptance decision.
- If a workaround is needed, use a security-approved dependency/version or a separate controlled repository.
- If accidentally disabled, immediately check which components were released and re-evaluate each affected component.
- Log who changed settings, when, why, and which components were impacted.

### 7.3. Components Downloaded Before Quarantine

Quarantine blocks proxy downloads while active; it does not automatically purge copies already sitting in local caches or build outputs. If an artifact may have been downloaded:

1. Identify the first download and related request logs.
2. Locate CI jobs/builds referencing the component name/version/digest.
3. Inspect package manager caches and runner images.
4. Determine whether derived images/archives were subsequently published to hosted/release repositories.
5. Identify deployments/runtimes that received the artifact.
6. Escalate to incident response if code execution or compromise is possible.

Sonatype's malware removal documentation emphasizes that if malware existed in a repository unquarantined, the component may already have been downloaded into development environments; notify InfoSec to perform forensics on those environments.

## 8. Step 4 — Containment for Hosted Repositories

Suspected internal artifacts must be handled according to active publish flows and permissions.

### 8.1. Cut Off Publishing Paths First

If a pipeline or publisher account is suspected of producing additional artifacts:

- Pause affected release jobs.
- Disable/revoke publisher tokens if credential compromise is suspected.
- Suspend add/edit permissions on affected repositories or namespaces.
- Check service accounts, roles, and other pipelines sharing credentials.
- Do not delete accounts/logs before preserving investigative data.

If a publisher token is exposed, revoke the credential in Nexus/your identity provider; simply deleting a CI variable does not invalidate an existing token.

### 8.2. Block Consumer Downloads

Choose measures fitting your architecture:

1. Remove the hosted repository from consumer groups if doing so does not expose bypass paths.
2. Revoke read/browse permissions for consumer roles on affected repositories/namespaces.
3. Update reverse proxies/routing per change/incident process if public endpoints exist.
4. Block deployments/promotions and any jobs mirroring/copying the artifact further.
5. For severe incidents, consider temporarily locking endpoints/repositories per approved procedures.

After changes, test using a real consumer account across:
- Direct hosted URLs.
- All group URLs containing the repository.
- Reverse proxy/registry hostnames.
- Cache mirrors and deployment endpoints.

Never use an admin account to prove access is blocked; admins may retain read access.

### 8.3. Physical/Logical Isolation in Nexus

You can design a dedicated hosted repository for evidence/quarantine with a clear name, separate blob store, and restricted roles. Only incident response/security can read it; ordinary consumers and CI lack access. However, **never manually move/redeploy a suspected artifact into that repository before preserving bytes, metadata, and logs**.

If copies are needed for analysis, create hashed evidence copies, store them read-only, and label them explicitly as copies. Keep the original artifact in a controlled location until the incident owner decides disposition. Never add a quarantine repository to consumer groups.

## 9. Staging and Promotion: Stopping Unapproved Artifacts from Advancing

Nexus Staging (under licensed entitlements) supports staged hosted repository workflows. CI can upload components into a staging repository, apply checks, and then promote/move them to a release repository. Staging supports build tags, states, rules, and promotion/discard; Sonatype documentation notes moving between hosted repositories does not duplicate artifacts.

Reference model:

~~~text
maven-dev-hosted
      |
      v
maven-staging
      |
  security + QA gate
      |
      v
maven-releases
~~~

For containers/images, topology must match format and actual Staging capabilities; do not assume all registries/groups support Maven-like promotion. Notably, Docker writable repositories that are members of a Docker group have Staging move restrictions per Docker group documentation.

When a suspicious staging artifact is discovered:

- Freeze the corresponding build tag/release candidate.
- Block promotion/moves into release.
- Preserve build metadata and the staging build's component list.
- Never discard staging before capturing evidence.
- If the artifact was already promoted, trace release repositories and downstream consumers.

Staging does not replace incident containment. Artifacts already in release repositories must be blocked at actual endpoints and investigated.

## 10. Step 5 — Investigate Origin and Blast Radius

### 10.1. Establish Artifact Identity

For each artifact, record:

- Format, name, version, repository, path, tag/digest.
- Asset/component identifiers shown by Nexus.
- Hash of the actual bytes.
- Publish/download timestamps if available.
- Upstream URL or source commit.
- Publisher/service account and pipeline run.
- Policy/Firewall violations, CVEs, or threat intelligence indicators.

Name and version are initial search keys, not sole proof of identity. For Docker, pin and compare digests; for archives, hash bytes; for package formats, capture all related assets such as POMs, tarballs, wheels, and manifests.

### 10.2. Trace Who Downloaded It

Search Nexus, reverse proxy, gateway, and CI access/request logs. Correlate requests with:

- Principal/token identity.
- Source IP, runner/host, or cluster node.
- Timestamp and timezone.
- HTTP method/path/status.
- User-Agent/package-manager version if present.
- Build job/run ID and repository URL.
- Artifact name/version/digest if logged.

Default logs do not always record full component identities or user agents. When missing, correlate timestamps, request paths, proxy logs, and build dependency graphs. Add supplemental logging/auditing post-incident to close future blind spots.

### 10.3. Locate Downstream Copies

Check:

| Potential Downstream Recipient | Examples to Trace |
|---|---|
| CI caches | Maven/Gradle/npm/pip caches, Docker layer caches |
| Build outputs | JARs, ZIPs, installers, SBOMs, generated images |
| Container registries | Image tags/digests pushed to hosted |
| Deployments | Kubernetes workloads, VMs, servers, edge devices |
| Release distribution | Raw downloads, package mirrors, object storage |
| Developer workstations | Local package caches, Docker images |
| External consumers | Mirrors, customer environments, or partner pipelines |

If the artifact is executable, assess process execution, network activity, secret access, and credential exposure across receiving environments. Nexus helps trace repository activity, not replace endpoint forensics.

## 11. Step 6 — Analyze and Decide Disposition

Security/incident owners review evidence and select a path:

| Assessment Outcome | Decision |
|---|---|
| False positive, artifact valid and permitted | Release from quarantine or reopen access under control |
| Policy violation granted time-bounded exception | Record risk acceptance, owner, scope, and expiry |
| Valid bytes but missing provenance | Keep blocked until build origin is verified |
| Wrong version/bytes without malware | Replace with verified build; preserve evidence of prior copy |
| Malicious/compromised | Preserve evidence, revoke distribution, and remove per incident plan |
| Inconclusive | Maintain isolation, expand analysis, never auto-release |

Every exception requires an owner, rationale, exact component/digest, repository, expiration, and review criteria. Never use a waiver for one component version to inadvertently approve all versions sharing that name.

### 11.1. Releasing from Repository Firewall Quarantine

Repository Firewall supports reviewing violations and releasing components once issues are resolved or policy violations are waived by decision. Automatic Quarantine Release can be configured to release components once no failing violations remain; scope and feature entitlement depend on the product.

Before releasing:

1. Confirm component identity and digest.
2. Verify violations were resolved/waived under the exact scope.
3. Confirm security owner approval.
4. Check that no other `FAIL` policies remain on the component.
5. Release the component via the Firewall UI.
6. Test a consumer proxy pull and record the outcome.
7. Monitor policy re-evaluation and audit trails.

Never release merely because a build is blocked or a developer urgently needs a dependency.

### 11.2. Removing Malicious Components

Sonatype instructs locating malware in the Repository Firewall dashboard, identifying name/version in Nexus, and deleting the component from the proxy repository. When an incident requires investigation, preserve evidence before the delete step.

After security owner authorization to delete:

1. Capture artifact bytes/metadata/logs per chain of custody.
2. Identify all repositories holding the component.
3. Delete the component via supported UI/API; never delete blobs directly.
4. Verify group and proxy endpoints no longer serve the component.
5. Monitor dashboard/Repository Health Check updates.
6. Check downstream copies and execute corresponding containment.

Sonatype documentation notes the malware banner may take up to 24 hours to update after components are deleted from proxy repositories. Do not treat a lingering banner as proof that deletion failed if API/Browse confirms removal; conversely, do not treat a cleared banner as proof that downstream copies are safe.

## 12. Safely Restoring Releases

After handling the artifact:

1. Identify a replacement artifact from an approved source commit/build.
2. Rebuild in a clean environment if needed.
3. Run tests, scans, policy evaluations, and generate SBOM/provenance.
4. Compare bytes/digests against the release manifest.
5. Publish under a new version/tag or new release candidate per policy.
6. Promote through staging/security gates if supported by workflow.
7. Update deployment manifests/lockfiles to pin verified versions/digests.
8. Confirm consumers fetch the exact new artifact.
9. Monitor error rates and pipelines post-incident.

Never reuse the same mutable version/tag for a replacement artifact if the organization requires traceability. For containers, deploy by digest; for packages, publish a new version or use formal ecosystem-supported yank/replace procedures.

## 13. Containment Runbook Template

~~~text
INCIDENT: SEC-YYYY-NNNN
OWNER:
SEVERITY:
DETECTED_AT:
ARTIFACT_FORMAT:
ARTIFACT_NAME_VERSION:
REPOSITORY_TYPE:
REPOSITORY_NAME:
PATH_OR_TAG:
DIGEST_SHA256:
SOURCE_UPSTREAM_OR_COMMIT:
PUBLISHER_IDENTITY:
FIRST_KNOWN_DOWNLOAD:
EVIDENCE_LOCATION:

[ ] Capture bytes/hash/metadata
[ ] Export audit/request/reverse-proxy logs
[ ] Record repository/group/privilege configuration
[ ] Suspend affected publisher/pipeline
[ ] Block proxy download or hosted/group consumer access
[ ] Test direct endpoint and all group routes
[ ] Identify CI caches and downstream builds
[ ] Identify deployed workloads and runtime exposure
[ ] Security review and decision documented
[ ] Release, replace or delete with approval
[ ] Validate new artifact by digest/provenance
[ ] Record closure and prevention actions
~~~

The template above is an operational checklist, not a Nexus command/API. Record the operator and timestamp for each step. Never store tokens or private keys in incident tickets.

## 14. Post-Incident Preventive Controls

| Control | Purpose | Evidence |
|---|---|---|
| Repository Firewall quarantine | Block policy-violating components at proxy | `FAIL` policy action, capability status, and tests |
| Private hosted repositories | Restrict read access to sensitive artifacts | RBAC and direct/group URL tests |
| Staging/promotion | Keep unapproved candidates out of release | Build tags, gate results, promotion logs |
| Immutable release policy | Prevent byte changes under the same version/path | Redeploy policy and digest records |
| Least-privilege publisher | Reduce accidental/malicious publishing blast radius | Role reviews, token ownership |
| CI provenance/SBOM | Trace source/build/dependencies | Attestations, SBOMs, commit/run IDs |
| Audit log export | Retain evidence beyond local retention | SIEM/evidence ingestion |
| Artifact access monitoring | Detect anomalous requests | Logs, dashboards, alerts |
| Consumer cache inventory | Know where artifacts propagated | Cache/runner/node inventory |
| Restore/incident drills | Ensure investigability and recovery | Drill records, RTO/RPO |

### 14.1. Alert Configuration

Monitor at minimum:

- New `Security-Malicious` or quarantine events.
- Publisher logins from unusual hosts/IPs.
- Component uploads outside assigned namespaces or release windows.
- Redeploys to identical paths/versions.
- Changes to group memberships, repository privileges, or Firewall capabilities.
- Component/repository deletions or blob store changes.
- Sudden download spikes for sensitive artifacts.
- Audit logs approaching retention or failing ingestion.

## 15. Actions Prohibited During an Investigation

- Never delete blob files directly or edit the Nexus database.
- Never disable quarantine to turn a pipeline green again.
- Never delete artifacts before capturing evidence, unless the incident commander authorizes emergency containment and records the risk of evidence loss.
- Never remove from a group alone while forgetting direct hosted/proxy endpoints.
- Never assume deleting from Nexus recalls copies already downloaded into caches or deployments.
- Never use an admin token to test consumer access.
- Never store tokens/secrets inside incident evidence.
- Never release/waive a violation solely because a version is needed for a build.
- Never treat checksums issued by the same suspect source as proof of provenance.
- Never alter original audit logs.

## 16. Hands-On Exercise: Isolating Artifacts While Preserving Investigability

### Exercise A — Component Quarantined at Proxy

1. Create a lab proxy attached to the Repository Firewall capability.
2. Use a test policy with action `FAIL` at the Proxy stage.
3. Request a violating component inside the lab environment.
4. Inspect the response and quarantine details received by the build.
5. Confirm the component cannot be downloaded through the proxy.
6. Export Repository Results and record evidence.
7. Identify which caches must be hunted if the component was previously downloaded.

**Outcome:** distinguish quarantined components from components that already entered build caches.

### Exercise B — Suspected Internal Artifact in Hosted

1. Publish a lab file to Raw hosted or an image to Docker hosted.
2. Record hash, publisher identity, and request/audit evidence.
3. Use consumer/group endpoints to prove the file is accessible.
4. Remove hosted from the consumer group or revoke read permissions per the lab scenario.
5. Retry using a consumer account via direct URL and group URL.
6. Keep artifacts/evidence read-only; do not delete blobs.
7. Verify the publisher role is blocked if the pipeline was marked compromised.

**Outcome:** consumers can no longer download the artifact across identified endpoints, yet evidence remains preserved.

### Exercise C — Testing Consequences of Disabling Quarantine

Simulate only in a lab environment:

1. Place a test component into quarantine.
2. Record status and pull results.
3. Disable quarantine per the test scenario.
4. Observe that previously quarantined components may become released.
5. Re-enable and check whether old components automatically re-quarantine.
6. Document operational rules prohibiting disabling in production.

**Outcome:** understand why disable/enable is not a safe pause/resume mechanism.

### Exercise D — Investigate and Recover

1. Create an incident record with artifact identity and digest.
2. Export audit/request logs and repository configuration.
3. Locate CI jobs/builds using the artifact.
4. Build a replacement artifact from a clean source commit.
5. Scan, generate manifest/SBOM, and verify digest.
6. Publish the new version to the appropriate staging/hosted repository.
7. Run consumer pulls and deployment smoke tests.
8. Record release/removal decisions and close the incident.

### PASS Criteria

| Criterion | Evidence |
|---|---|
| Classification | Alert type and scope identified |
| Identity | Format/name/version/repository/digest recorded |
| Evidence | Bytes, hashes, metadata, audit and request logs retained |
| Containment | Publishing/downloads blocked across direct and group routes |
| Firewall | Understands `FAIL` policy, quarantine, and disable impact |
| Hosted | Isolated via RBAC/endpoints with evidence preserved |
| Blast radius | CI caches, build outputs, images, and runtimes traced |
| Decision | Security owner and rationale documented |
| Remediation | Replace/release/delete performed with approval |
| Recovery | New artifact verified by digest/provenance |

## 17. Self-Check Questions

1. **Which flow does Repository Firewall quarantine protect?** Violating components when requested through a configured proxy repository.
2. **Are hosted artifacts automatically quarantined by the proxy capability?** No; dedicated hosted containment procedures are required.
3. **Which policy action places a component into quarantine at the proxy stage?** `FAIL`.
4. **What consequence can disabling quarantine cause?** Currently quarantined components may be released and will not automatically re-quarantine when re-enabled.
5. **Why must hashes be captured before deletion?** To accurately identify bytes and prove evidence was not altered.
6. **What do Nexus audit logs record?** Configuration changes and asset/component add/delete actions performed by users or internal processes.
7. **How long are local audit logs retained per documentation?** Up to 90 days; export promptly per incident retention policies.
8. **Is removing an artifact from a group sufficient?** No; check direct hosted/proxy URLs and all group routes.
9. **What about artifacts downloaded prior to quarantine?** Hunt local caches, CI workspaces, build outputs, and deployments.
10. **Should blobs be deleted directly to block downloads?** No; use supported UI/API methods and keep metadata consistent.
11. **What does Staging help with?** Isolating candidates, applying gates, and promoting/moving between hosted repositories under supported entitlements.
12. **Who decides releases from quarantine?** Security/policy owners via waiver/approval workflows.
13. **Does a checksum prove creation origin?** No; trusted provenance/attestations are required.
14. **When should an artifact be deleted?** After evidence is preserved and the incident owner approves remediation.
15. **How do you confirm containment succeeded?** Test with a consumer account across all direct/group/registry endpoints and check downstream routes.

## Official References

- [Sonatype – Firewall Audit and Quarantine Capability](https://help.sonatype.com/en/firewall-audit-and-quarantine-capability.html): per-repository audit/quarantine configuration and impact of disabling.
- [Sonatype – Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html): `FAIL` policy at proxy stage and component behavior in quarantine.
- [Sonatype – Guide to Removing Malware](https://help.sonatype.com/en/guide-to-removing-malware.html): locating malware, removing proxy components, and notifying InfoSec if likely downloaded into development environments.
- [Sonatype – Malware Risk](https://help.sonatype.com/en/malware-risk.html): `Security-Malicious`, Automatic Malware Management, and remediation.
- [Sonatype – Auditing](https://help.sonatype.com/en/auditing.html): audit logs, event attributes, rotation, and retention.
- [Sonatype – Staging](https://help.sonatype.com/en/staging.html): hosted repositories, component tags, builds, and REST promotion/move.
- [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): pipeline gates, promotion, and zero artifact duplication.
- [Sonatype – Repository Results View](https://help.sonatype.com/en/repository-results-view.html): component status, violations, and quarantine timestamps.
- [Sonatype – Automatic Quarantine Release](https://help.sonatype.com/en/automatic-quarantine-release.html): conditions for auto-releasing once violations no longer fail.

*Repository names, hosts, incident IDs, artifacts, and digests in examples are illustrative. Quarantine, Firewall, Staging, and audit capabilities depend on Nexus version, edition/license, and IQ Server configuration. In production incidents, follow your organization's incident response policy; preserve evidence prior to deletion and verify containment across every endpoint consumers actually use.*
