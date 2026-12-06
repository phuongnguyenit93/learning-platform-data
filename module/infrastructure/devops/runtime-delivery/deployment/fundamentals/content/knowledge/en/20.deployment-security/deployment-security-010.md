# Handling Suspect Packages, Leaked Credentials, or Compromised Deployment Sources

A deployment-chain security incident can start from a malicious package, a token leaked in logs, a hijacked CI/CD account, or an unauthorized commit in a configuration repository. The impact does not stop at the pipeline: attackers can tamper with artifacts, steal secrets, alter manifests, deploy unauthorized workloads, or establish persistence surviving removal of the suspect version.

When signs of compromise emerge, top priorities are **halting further untrusted changes, preserving evidence, scoping the blast radius, and recovering from verified sources**. Merely rolling back an image tag or reverting a suspicious commit is rarely enough. Credentials may remain valid, runners may retain persistence, compromised packages may have entered multiple artifacts, and running workloads may already have mutated data or triggered external side effects.

This lesson explains how to respond to suspect packages, leaked credentials, or compromised deployment sources; how development, platform, security, and operations teams coordinate; and which gates must pass before reopening pipelines and traffic.

## 1. Recognizing three incident categories

Three incident categories can appear independently or together:

- **Suspect package or artifact:** dependencies showing anomalous versions, substituted packages, mismatched image digests, invalid signatures, untrusted download origins, or behavior diverging from tested builds.
- **Leaked credentials:** CI tokens, deploy keys, cloud credentials, registry passwords, signing keys, kubeconfigs, service account secrets, or vendor credentials exposed in logs, repositories, images, tickets, or local machines.
- **Compromised deployment source:** unauthorized edits to source or GitOps repositories, bypassed branch protections, tampered pipeline definitions, build scripts, deployment manifests, or runners, or compromised accounts holding merge/deploy privileges.

Early warning signs may include:

- Artifacts published from unfamiliar pipelines or builders.
- Image digests changing while tags and release versions stay identical.
- Unexplained changes in package lockfiles or dependency trees.
- Missing, invalid, or unauthorized-identity signatures, provenance, or attestations.
- Pipelines running off-schedule, on unexpected runners, or accessing unusual secrets.
- Commits altering manifests, workflows, permissions, or source URLs without matching requests.
- Credentials used from unusual IPs, runners, regions, or hours.
- Unexpected workloads, service accounts, keys, webhooks, or scheduled jobs appearing outside process.
- Logs showing access or deployments inconsistent with release records.

A single isolated indicator does not always prove compromise. Nevertheless, whenever credential or artifact control may have been lost, treat the situation with full severity until ruled out by evidence.

## 2. Triaging severity and appointing an incident lead

Immediately upon detection, appoint an incident lead empowered to coordinate across teams. Supply-chain incidents typically involve representatives from security, platform/DevOps, service owners, repository owners, and data or business owners if side effects occurred.

Triage around these questions:

- Which credentials leaked and how broad are their permissions?
- Which artifacts or packages are impacted, and where were they published, deployed, or downloaded?
- Were source repositories, pipeline definitions, or GitOps repositories modified?
- Were runners or builders compromised and are they still active?
- Which workloads are currently running suspect artifacts?
- Is there evidence of unauthorized access, exfiltration, or data tampering?
- Which other systems share the affected credentials, packages, or signing identities?
- Is the incident ongoing or contained?

Practical severity tiers:

| Tier | Example | Initial response |
|---|---|---|
| Unverified suspicion | Anomalous new dependency with no deployment signs yet | Hold artifact, verify provenance and origin |
| Narrow-scope credential leak | Test token or single-environment deploy credential | Revoke/rotate credential and inspect audits |
| Suspected pipeline or source compromise | Tampered workflow or anomalous runner behavior | Pause affected deploy paths, isolate runners, preserve evidence |
| Malicious artifact published or running | Untrusted image/package reached production | Block promotion, locate workloads, isolate, and plan recovery |
| Unauthorized access or data impact | Secrets abused; data read, altered, or deleted | Escalate to major incident process; engage legal/privacy per policy |

Never delay blocking actively abused access just to finish investigation. Pair rapid containment with preserving logs, snapshots, and timelines so crucial evidence is not lost.

## 3. Stopping pipelines from distributing suspect artifacts

When reasonable grounds exist that the build/deploy chain is untrusted, stop downstream steps from spreading changes.

Actions may include:

1. Pause promotion or release gates for affected services and environments.
2. Disable affected pipelines or workflows within necessary scope.
3. Freeze publishing of suspect packages/images into production registries.
4. Mark suspect artifacts and packages as quarantined or blocked in management systems.
5. Suspend GitOps auto-sync or promotion for impacted applications per runbook with an owner.
6. Retain artifacts, manifests, build logs, and metadata for investigation—avoid immediate deletion.
7. Notify teams sharing the affected packages, base images, or credentials.

Avoid shutting down the entire organization's CI/CD if impact is cleanly bounded to one project or identity. Equally, never keep deploying from a suspect builder, repository, or credential merely because pipeline exit codes stay green.

If a GitOps controller continues reconciling a compromised repository, it can redeploy malicious state. Secure the desired-state source and decide whether to suspend reconciliation in that scope, resuming sync only from a verified clean revision.

## 4. Preserving evidence and building a timeline

Before deleting runners, packages, or resources, collect evidence as permitted. Establish what happened, within what window, under which identities, and touching which resources.

Evidence to preserve includes:

- Commit SHAs, branches, tags, pull requests, and repository audit logs.
- Pipeline run IDs, workflow revisions, runner identities, job logs, and execution timestamps.
- Artifact digests, package names/versions, registry paths, manifests, and signatures.
- Existing provenance/attestations, SBOMs, and scan results.
- Audit logs from identity providers, secret managers, cloud accounts, registries, and clusters.
- Credential IDs, scopes, creation times, usage logs, and revocation times.
- Image/container metadata, deployment revisions, Pod events, and runtime logs.
- Network flow, access, and connection logs where retained.
- Forensic snapshots or copies per organizational procedure.

Build a unified timeline normalized to UTC or a designated timezone, noting clock sources. Store originals with restricted access and analyze copies. Record checksums or integrity metadata on evidence bundles where internal procedures require.

Never paste plaintext secrets into incident tickets, chats, or reports. Reference credential IDs and secret manager paths instead. If logs contain tokens, protect those logs as sensitive data with tight access controls.

Do not run automated cleanup, purge images, or reset runners before planning evidence preservation. If emergency isolation is urgent, log the action, timestamp, and operator, taking snapshots or exporting logs first whenever it does not delay containment.

## 5. Handling leaked credentials

Treat exposed credentials as copied, even without visible unauthorized usage. Deleting a secret line from a repository or log does not invalidate the credential.

Response workflow:

1. Identify credential type, owner, scope, environment, and accessible resources.
2. Locate every place the credential appeared: source history, logs, artifacts, variables, runners, terminals, tickets, or external systems.
3. Revoke or disable the exposed credential via its issuer.
4. Inspect audit logs for anomalous usage before and after suspected exposure.
5. Mint replacement credentials through a trusted workflow with minimal scope and appropriate lifetime.
6. Update the secret manager and required consumers.
7. Verify services, pipelines, and workloads switch to the new credential.
8. Confirm no consumers rely on the old credential; delete or disable the old one once cutover succeeds.
9. Retain audit records and revocation proof.

Do not rotate a secret in only one pipeline if multiple environments, runners, or services share it. Map all dependencies before replacing so no stray copy retains access. For broad admin credentials, prioritize immediate revocation and manage controlled service disruption.

### Distinguishing credential types

| Category | Examples | Scope to check |
|---|---|---|
| Source control | PAT, deploy key, app token | Repositories, organizations, read/write rights, webhooks |
| CI/CD | Runner token, pipeline variable, OIDC trust | Projects, environments, workflows, and jobs |
| Cloud | Access key, role session, service principal | Accounts/subscriptions, resources, and IAM permissions |
| Container registry | Push/pull credentials | Repositories, namespaces, and publish rights |
| Cluster | Kubeconfig, service account token | Clusters, namespaces, RBAC, and deploy rights |
| Signing | Code-signing key, cosign identity/key | Signed artifacts, trust policies, and key rotation |
| Secret backend | Vault token or secret manager identity | Paths, roles, policies, and leases |

Prefer workload identities or short-lived credentials over static secrets wherever supported. For OIDC federation, tighten subject, audience, issuer, and trust conditions so unrelated repositories or workflows cannot assume deploy identities.

## 6. Credential rotation does not end when a new secret is created

After issuing replacement credentials, verify actual runtime usage. Runners or processes may cache tokens in memory; workloads may read secrets only at startup; clients may cache credentials until expiry.

Determine:

- Is the credential loaded at startup or fetched dynamically?
- Must workloads or runners restart to pick up the new value?
- Until when can old issued tokens remain valid?
- Do independent refresh tokens or sessions outlive the original credential?
- Do copies linger inside image layers, caches, artifacts, or backups?
- Do external automations outside the pipeline share the same credential?

With time-bound tokens, revoking the root credential may not immediately kill derived sessions depending on the issuer. Check revocation mechanisms for sessions, refresh tokens, signing keys, and trust relationships. If a signing key leaked, identify all artifacts signed during the exposure window and review whether policies still trust those signatures.

Never log new credentials to verify rotation. Use identity audits, secret-free connection checks, and minimal operations to confirm effective permissions.

## 7. Suspect packages or artifacts: quarantine and verify origin

When a package or image looks suspicious, do not merely remove the version from a dependency file. Trace every artifact built from it and every environment it reached.

Initial steps:

- Record package name, version, registry/source, digest, and download timestamp.
- Flag the package/artifact as suspect in registries or release managers.
- Block pipelines from pulling or publishing that version.
- Identify builds, images, and releases containing the package.
- Preserve artifact copies and metadata required for analysis.
- Inspect signatures, provenance, builder identity, and dependency origins.
- Determine whether the package could have been swapped post-build via mutable tags or registry compromise.

For container images, identify content strictly by immutable digest. Mutable tags like `latest` or version tags can be repointed, so tags never prove a running image matches what was tested.

If a suspect package lives inside a base image, enumerate every child image inheriting from that base. If a dependency spans multiple services, expand tracing via SBOMs and build metadata rather than stopping at the first repository discovered.

Quarantining does not mean destroying evidence. Keep the artifact in access-restricted quarantine storage while blocking pulls and deployments across normal distribution paths.

## 8. Verifying signatures, provenance, and SBOMs

Three evidence types aid supply-chain assessment:

- **Artifact signature:** confirms the artifact was signed by a trusted identity or key and remains unchanged since signing.
- **Provenance/attestation:** documents source, builder, workflow, and build parameters.
- **SBOM:** enumerates packages and dependencies inside an artifact in standard formats.

This evidence is reliable only when trust policies are properly governed. A valid signature from a compromised key proves nothing about safety. Provenance emitted by a compromised runner cannot be trusted. SBOMs may omit components if builds or collection tools were tampered with.

During verification, confirm:

1. Artifact digest matches the release record and running image exactly.
2. Signatures belong to identities/keys authorized for that repository, branch, and workflow.
3. Provenance links the expected source revision, builder, and build parameters.
4. The builder is a controlled environment showing no compromise indicators.
5. The SBOM corresponds to the exact digest, not merely a shared tag name.
6. Dependencies are pinned or locked per process, with no unapproved foreign packages.
7. Scan and policy checks satisfy release criteria.

If a signing key or builder identity is suspect, never rely on old signatures alone to keep deploying. Verify origins independently, rotate trust material systematically, and rebuild inside a clean environment.

## 9. When a source or GitOps repository is compromised

Deployment sources can be altered via unauthorized commits, force pushes, workflow edits, added dependencies, altered image references, swapped secret mappings, RBAC changes, or modified reconciliation policies.

When repository compromise is suspected:

- Preserve audit logs, commit graphs, branches/tags, and pull requests.
- Identify which user account, app token, deploy key, or bot made the changes.
- Audit branch protections, required reviews, `CODEOWNERS`, and bypass permissions.
- Inspect workflow files, reusable workflows, action versions, and build/deploy scripts.
- Inspect manifests, Helm/Kustomize sources, image digests, secret references, and RBAC.
- Inspect added or modified webhooks, deploy keys, and automation integrations.
- Lock merges and deployments within scope until the source of truth is verified.
- Create recovery commits from a trusted revision under controlled review.

Never merely revert a suspicious commit and assume the repository is clean. Attackers may have planted persistence in workflows, branch protection rules, bots, webhooks, or runners, or modified related files in earlier commits. Review all changes across the exposure window and audit access rights.

For GitOps, identify which branch, tag, or commit the controller tracks. If source was altered, the controller may already have reconciled malicious state. Inspect both desired state in Git and observed state on clusters—they may have diverged.

## 10. Compromised runners and builders

Runners and builders commonly hold access to source code, artifact registries, signing identities, and deploy credentials. A compromised runner lets attackers alter outputs or steal secrets mid-job.

Indicators to inspect:

- Unfamiliar runners or hosts outside approved pools.
- Unexpected changes to runner images, toolchains, or base environments.
- Job steps downloading and executing scripts from unknown origins.
- Unusual processes, outbound connections, or scheduled tasks.
- Build caches or workspaces shared across mismatched trust boundaries.
- Secrets read by jobs that do not require them.
- Artifacts published by runner identities differing from expected provenance.

Containment includes isolating runners, revoking registration tokens, killing active jobs, revoking credentials reachable by the runner, and preserving snapshots/logs per procedure. Never reuse a suspect runner for trusted builds merely by wiping its workspace. Provision fresh runners from verified images and configs with newly issued identities and permissions.

Build caches can harbor tampered files or outputs. During recovery, reuse caches only if origin and integrity are verified; otherwise rebuild cleanly without sharing caches with suspect runners.

## 11. Determining the blast radius

Incident impact frequently extends beyond the first artifact discovered. Trace end to end from source to runtime:

~~~text
Source repository / dependency
          |
          v
CI workflow and runner
          |
          v
Build output and provenance
          |
          v
Artifact/package registry
          |
          v
Release manifest / GitOps source
          |
          v
Deployment controller
          |
          v
Runtime workload and external services
~~~

At each link, identify:

- Relevant revisions, versions, digests, or identities.
- Potentially affected timeframe.
- Pipelines and environments that consumed it.
- Derived or inherited artifacts created.
- Deployed services, regions, clusters, tenants, or workloads.
- Credentials reachable from those resources.
- Data or external side effects potentially triggered.

Use build metadata, SBOMs, registry audits, deployment records, and runtime inventories to compile the list. Where provenance or inventory has gaps, explicitly document unverified regions and widen containment under conservative assumptions.

Never conclude "unaffected" simply because logs show nothing. Logs may be incomplete, truncated, or purged. Distinguish clearly between *confirmed affected*, *potentially affected*, and *verified unaffected*.

## 12. Isolating workloads and protecting live data

If suspect artifacts are already running, decide whether to isolate workloads or replace them immediately, weighing severity, workload criticality, and service continuity.

Options include:

- Stopping ingress traffic or draining workloads from backend pools.
- Blocking egress to unnecessary destinations during investigation.
- Pausing workers or consumers that could continue generating side effects.
- Isolating namespaces, nodes, or workloads within approved scope.
- Replacing images with verified artifacts when a safe path exists.
- Capturing forensic copies and logs before termination when feasible.

Balance containment with service continuity. For workloads handling payments, data mutations, or message streams, abrupt termination can leave transactions in ambiguous states. Coordinate with service owners on draining, queue pausing, idempotency, and reconciliation.

If active exfiltration or unauthorized activity is underway, prioritize severing access paths and protecting data per major incident protocols. Record every network, policy, and workload adjustment to evaluate containment impact.

## 13. Rebuilding from trusted sources

Once source, credentials, and builders are clean, produce fresh artifacts from a verifiable chain. Never merely retag or copy a suspect artifact into another registry.

A trustworthy rebuild sequence:

1. Select a source revision verified through review and audit.
2. Inspect dependency manifests and lockfiles; strip suspect packages or pin verified versions.
3. Run fresh runners built from standard images and audited configurations.
4. Issue short-lived, tightly scoped credentials solely to required jobs.
5. Build in a controlled environment restricting outbound network access and external sources.
6. Generate SBOMs, provenance, and signatures using new or verified identities.
7. Scan artifacts and enforce policies prior to publishing.
8. Publish by immutable digest and mark old releases blocked.
9. Deploy to an isolated environment for verification.
10. Promote through release gates while closely monitoring traffic.

If a signing key leaked, update trust policies and audit every artifact signed within the exposure window. Attach new signatures to verified keys/identities; re-signing an untrusted artifact never makes its contents safe.

## 14. Ordered recovery of credentials, sources, and deploy permissions

Recovery steps must avoid reopening attack paths while another layer remains dirty. Exact order varies by incident, yet commonly follows:

1. Isolate or revoke suspect identities.
2. Audit access rights and purge persistence across source control, runners, webhooks, bots, and cloud identities.
3. Restore repositories from trusted revisions; re-enable branch protection, reviews, and audits.
4. Provision clean runners/builders and verify toolchains.
5. Rotate credentials and update consumers.
6. Verify registries, signing identities, provenance policies, and artifacts.
7. Produce fresh releases from trusted sources.
8. Update GitOps desired state via reviewed commits.
9. Monitor reconciliation and verify running workloads.
10. Reopen promotion gradually per environment and narrow scope.
11. Reconcile data, messages, and external side effects.
12. Restore full automation only after all security gates pass.

Never restore broad deploy privileges merely because a fresh pipeline succeeded. Audit all active principals, roles, tokens, webhooks, and trust policies, removing temporary incident overrides once no longer needed.

## 15. Rollback does not replace security incident response

Rolling back an image or reverting a commit removes a version from traffic, yet proves neither that attackers lost access nor that systems are clean.

Before rolling back, verify:

- Is the older artifact genuinely trusted with a verified digest?
- Is the older binary compatible with current schemas and data?
- Does the older version still rely on leaked secrets or tokens?
- Did old workloads share compromised runners, nodes, volumes, or credentials?
- Have side effects from the suspect artifact already occurred?
- Could a GitOps controller redeploy malicious manifests?
- Does the older artifact also embed the suspect package or base image?

In some incidents, rolling back still leaves malicious dependencies or exposed secrets intact. Rebuild, rotate secrets, patch source, and reconcile data in parallel. A forward-fix is often required rather than returning to an artifact that fails current trust policy.

With GitOps, reflect all recovery edits on managed resources back into the source of truth post-containment. Patching clusters directly risks controllers reconciling back to unsafe desired state.

## 16. Checking data and side effects after compromise

If credentials or artifacts may have been abused, assess impact beyond deployment boundaries:

- Databases: queries, mutations, exports, newly created users, or granted roles.
- Object storage: reads, downloads, overwrites, or deleted objects.
- Message brokers: publishes, consumes, purges, or rogue consumers.
- Payments/email/webhooks: external transactions, notifications, or API calls.
- Cloud control plane: provisioned resources, network changes, IAM edits, or snapshots.
- Identity providers: tokens, sessions, keys, app registrations, or role assignments.
- Secret managers: read events, new secret versions, or modified policies.

For data impacts, partner with data owners and security to scope unauthorized reads/writes, recovery needs, and notification duties under organizational policy. Never delete or alter suspect data before preserving evidence and checking consistency.

For external side effects, distinguish requests sent, provider-accepted requests, and completed operations. Use transaction references, event IDs, or correlation IDs to reconcile. Compensating actions must be idempotent and business-approved.

## 17. Criteria for reopening pipelines and promotion

Reopen pipelines only with evidence confirming the delivery chain is trustworthy again. Release gates may verify:

| Gate | Condition to confirm |
|---|---|
| Source integrity | Revisions and workflows reviewed; branch protection and access restored |
| Identity | Old credentials revoked/disabled; principals and trust policies verified |
| Runner/builder | Clean build environment; image and toolchain verified |
| Dependencies | Packages, lockfiles, registry sources, and versions approved |
| Artifact | Digest, signature, provenance, and SBOM pass policy |
| Deployment source | GitOps manifests/config revisions match trusted source |
| Runtime | Workloads run expected digests with zero suspect instances remaining |
| Data and side effects | Impact scoped and compensation plan owned |
| Monitoring | Auditing, alerting, and telemetry operational |
| Authorization | Least-privilege deploy permissions restored with auditing |

Start with isolated or staging environments, then narrow-scope production canaries, watching security and operational metrics together. Never scale production while running artifacts remain unverified or credentials retain unexpected breadth.

## 18. Communication and coordination during incidents

Supply-chain incidents span multiple teams and stakeholders. The incident lead should maintain a controlled single source of truth covering:

- Confirmed facts vs. items under active investigation.
- Potentially impacted services, environments, and artifacts.
- Containment actions taken and timestamps.
- Impact on availability, data, and users.
- Deploy freeze, credential rotation, and recovery decisions.
- Owners assigned to each workstream.
- Next update time and closure criteria.

Separate verified facts from hypotheses. Keep raw credentials, unnecessary exploit details, and personal data out of broad channels. If customers, personal data, or contractual duties may be affected, coordinate with designated teams per organizational notification policy.

Prevent multiple teams from editing the same credentials, repositories, or resources uncoordinated. Track operators and status to prevent duplicate rotations, colliding deploys, or accidentally re-enabling revoked rights.

## 19. Example: leaked CI token and suspect package reaching production

Suppose a pipeline log accidentally printed a registry token with package read and publish rights. Soon after, a dependency shows a new version absent from reviewed changes. An image builds, deploys to staging, and promotes to part of production before an alert triggers.

**Containment:**

1. Halt release promotion and pipelines referencing the affected token.
2. Revoke the registry token and audit pull/push logs for anomalies.
3. Isolate the runner from the suspect job, preserving logs, workspace metadata, and image digests.
4. Quarantine the package and image, blocking pulls or publishes of that version.
5. Inventory every service, environment, and image containing the dependency.

**Investigation:**

1. Diff lockfiles, source revisions, and build provenance against the approved release.
2. Audit runners, workflows, and repositories for unauthorized edits.
3. Determine whether the token published other packages or altered other artifacts.
4. Inspect workloads that ran the suspect image and related registry/cloud access.
5. Categorize findings clearly into confirmed affected, potentially affected, and unable to rule out.

**Recovery:**

1. Restore source and dependencies from a trusted revision.
2. Provision clean runners with fresh least-privilege credentials.
3. Rebuild artifacts, generate SBOM/provenance/signatures, and verify digests.
4. Test in staging, validating schemas and side effects.
5. Roll out the trusted artifact via canary, replacing suspect workloads.
6. Reconcile data, messages, and external calls during the exposure window.
7. Reopen promotion once source, identity, builder, artifact, and runtime all pass release gates.

Simply swapping the production image does not address the leaked token or poisoned registry package. Each layer must be remediated in parallel and verified independently.

## 20. Deployment security incident checklist

When a package, credential, or deployment source is suspect, confirm:

- [ ] An incident lead and owners for security, platform, source, service, and data are assigned.
- [ ] Affected pipelines and promotions are constrained or paused within scope.
- [ ] Suspect artifacts/packages are quarantined and blocked from further distribution.
- [ ] Evidence across source, pipeline, runner, registry, identity, and runtime is preserved.
- [ ] Leaked credentials are identified, revoked/rotated, and audited.
- [ ] Related sessions, refresh tokens, deploy keys, and trust relationships are evaluated.
- [ ] Repositories, workflows, branch protections, webhooks, bots, and bypass rights are audited.
- [ ] Suspect runners/builders are isolated and replaced with clean verified environments.
- [ ] Affected artifacts, workloads, regions, tenants, and data are inventoried.
- [ ] Digests, signatures, provenance, SBOMs, and dependencies are verified from trusted sources.
- [ ] Rollbacks are evaluated alongside schemas, data, credentials, and side effects.
- [ ] Suspect workloads are isolated or safely replaced per plan.
- [ ] Data, messages, and external side effects are reconciled with business owners.
- [ ] GitOps source of truth is restored and reconciliation verified.
- [ ] Security release gates pass before reopening pipelines and promotion.
- [ ] Recovery records and post-incident lessons are documented without secrets.

Deployment security incidents must be treated as a trust failure across the entire supply chain. Clean packages do not suffice if builders are compromised; signed artifacts do not suffice if signing identities leaked; reverted commits do not suffice if credentials remain valid or side effects occurred. Recovery is trustworthy only when source, identity, runners, dependencies, artifacts, desired state, and runtime are all verified, and data plus external impacts are reconciled.
