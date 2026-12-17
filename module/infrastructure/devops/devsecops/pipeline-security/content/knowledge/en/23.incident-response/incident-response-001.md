# Detecting Signs of Pipeline, Runner, or Package Compromise

A CI/CD pipeline is a chain of systems with access to source code, dependencies, secrets, signing services, artifact registries, and deployment environments. When one link is compromised, changes can propagate to downstream steps while still producing a build or release that appears normal. Therefore, incident response must detect anomalous indicators across the control plane, workflows, runners, identities, packages, artifacts, and deployments.

Signs of tampering are not always obvious malware alerts. They can be an unfamiliar workflow revision, a sudden spike in token permissions, a runner operating outside its schedule, a package with a different digest, an artifact missing provenance, log gaps, an anomalous signing identity, or a deployment that cannot be linked to an approved release. A single indicator may result from a legitimate change; multiple correlated indicators sharing the same run, principal, or artifact can indicate a supply chain incident.

This lesson focuses on building baselines, identifying indicators of compromise, correlating events across the pipeline, and distinguishing normal activity from behavior that requires investigation. When credible indicators appear, prioritize preserving evidence, isolating the affected scope, revoking at-risk permissions, and re-verifying artifacts before resuming releases.

## 1. Scope of Observation in a CI/CD Pipeline

An intrusion can originate in source control, a developer account, a workflow, a third-party action, a runner, a package registry, a build dependency, a signing service, or a cloud account. Therefore, observing only build job logs is insufficient.

Domains to monitor:

| Domain | Component | Indicators to Detect |
|---|---|---|
| Source control | Repository, branch, tag, pull request, ruleset | Unauthorized changes, bypassed reviews, unfamiliar actors |
| Pipeline control plane | Workflow, CI settings, runner registration, secrets | Unusual permission or configuration changes |
| Runner | Host, image, agent, workspace, cache | Unusual processes, network activity, images, or persistence |
| Identity | User, service account, OIDC, token, signing role | Unexpected tokens/roles, escalated privileges, or out-of-scope access |
| Dependency | Package, action, plugin, base image | Version/digest changes, unapproved sources |
| Artifact | Binary, image, package, SBOM, provenance | Digest mismatch, unfamiliar signature, missing evidence |
| Registry | Upload, overwrite, delete, promotion | Artifact replaced or released outside the workflow |
| Deployment | Release, cluster, cloud resource, runtime | Deployment without approval or mismatched digest |
| Telemetry | Log, audit, alert, collector | Gaps, unusual timestamps, disabled or tampered logs |

Inventory components and trust flows before designing detections. Without knowing which runners are permitted to build for production, which workflows are allowed to sign, or which registry is the authoritative source, it is difficult to distinguish legitimate activity from signs of compromise.

## 2. Building a Baseline for Normal Activity

Detection requires knowing the normal state in order to spot deviations. A baseline is not merely a list of IPs or runner names; it describes allowed behavior by repository, workflow, principal, time, and environment.

Baseline data should include:

- Repositories, branches, and workflows authorized to release.
- Approved workflow revisions, reusable workflows, and action versions.
- Runner pools, image digests, operating systems, and agent versions.
- Principals/service accounts and roles permitted per job.
- Valid OIDC issuers, audiences, and claims.
- Registries, namespaces, package sources, and artifact destinations.
- Accepted dependency lockfiles, versions, and digests.
- Signing identities, key IDs, and signing policies.
- Normal build duration patterns, job sequences, and network egress.
- Environment approvals, deployment targets, and rollout patterns.
- Required log sources and heartbeat intervals.

Baselines need owners, versions, update timestamps, and reasons for change. Do not automatically learn every new behavior as normal, because an attacker can introduce malicious behavior and condition the system to accept it. Baseline changes involving permissions, signers, runners, or release workflows require independent review.

## 3. Distinguishing Legitimate Changes from Suspicious Changes

Not every unusual change is an intrusion. Emergency releases, runner migrations, action version upgrades, or registry changes can generate new signals.

During triage, check:

1. Does the change have an approved ticket/change record or pull request?
2. Does the actor have the appropriate owner status and role?
3. Did approval occur before the change?
4. Is the change within the expected scope and timeframe?
5. Was there an independent review for privileged changes?
6. Did the artifact digest, workflow revision, and provenance change as expected?
7. Do related systems record the same release/change ID?
8. Are there accompanying indicators such as new tokens, unfamiliar runners, or log gaps?

An operation with a change record can still be abused if an account or approval process is hijacked. A change record is supporting evidence, not a reason to automatically close an alert.

## 4. Anomalous Indicators in Source Control

Source control determines what code and workflows enter the build. Monitor these events:

- Changes to branch protection or rulesets.
- Disabling required reviews, status checks, or signed commit policies.
- Adding or modifying repository administrators.
- Changes to deploy keys, webhooks, app installations, or token permissions.
- Creating release branches/tags outside the standard process.
- Force-pushing or deleting protected tags.
- Pull requests merged by an unauthorized actor.
- Changes to `CODEOWNERS` or workflow files lacking required reviews.
- Adding unfamiliar submodules, dependency sources, or remote repositories.
- Changing the default branch or repository visibility.
- Creating a release from a commit without a corresponding review history.

A notable indicator is a workflow or policy modified right before a release, especially when the change reduces approvals, increases permissions, or redirects artifact destinations. Correlate commit SHA, author identity, approver, timestamp, and executed workflow revision.

## 5. Anomalous Indicators in Workflows and the CI Control Plane

Workflows define triggers, permissions, runners, and step order. Monitor both workflow files in Git and control-plane configurations outside the repository.

Indicators:

- A new workflow appears or an existing workflow is modified outside the change process.
- A new trigger allows execution on unexpected events.
- A job receives additional write, deploy, or OIDC permissions.
- Secrets are moved from a narrow scope to workflow-wide or repository-wide scope.
- Actions/reusable workflows switch to unreviewed sources or revisions.
- A release job bypasses scan, approval, signature, or provenance gates.
- Artifacts are uploaded to a different registry/namespace.
- Runner labels or pools change to unmanaged machines.
- Workflow schedules or manual triggers are added off-schedule.
- A new CI administrator, webhook, or integration is granted access.
- Log/audit configuration is disabled or narrowed in scope.
- Workflow runs appear from branches, actors, or events outside the baseline.

Pay particular attention to changes that reduce observability or allow the same job to run untrusted code while holding production permissions.

## 6. Indicators of Runner Compromise

Runners execute code and often have access to source, temporary tokens, caches, and artifacts. Anomalous indicators can appear in the host, container, processes, network, or post-job state.

Indicators to investigate:

- A new runner registers or an old runner reappears off-schedule.
- Runner image/agent version or boot measurement changes without approval.
- A job runs on a runner pool of the wrong trust tier.
- Processes or services persist after a job completes.
- Workspaces, startup scripts, scheduled tasks, or service configurations change outside the baseline.
- Outbound connections to domains/IPs not in the dependency or service allowlist.
- A runner accesses metadata endpoints or cloud APIs unnecessary for the job.
- A job reads files, volumes, or caches belonging to another job.
- Unexplained spikes in CPU, network egress, or job duration.
- A runner fails to perform cleanup or reports unexplained offline status.
- Log agents are missing, stopped, or have discontinuous timestamps.
- The host creates artifacts outside defined paths or processes.

Do not conclude a runner is compromised from a single unfamiliar process alone. Correlate the runner image, job commands, toolchain, owner, timing, and network destinations. If there are signs of persistence or out-of-scope credential access, isolate the runner and preserve disks/logs according to procedure.

## 7. Anomalous Indicators in Identity and Credentials

Compromised credentials can cause a pipeline to run the correct workflow but under the wrong principal or with excessive permissions.

Monitor:

- Tokens issued to unexpected workflows or audiences.
- OIDC subject, repository, ref, or environment claims differing from the baseline.
- Role assumptions from unauthorized runners/jobs.
- New service accounts or broadened role bindings.
- Tokens used after job completion or past expected TTL.
- Secret manager access from unrelated runners, regions, or services.
- Multiple failed authentication attempts or denied secret accesses.
- Signing requests from workflows not on the allowlist.
- Key rotation, key disabling, or trust policy changes outside the change process.
- Principals reading secrets unnecessary for the job or environment.
- Credentials used from multiple uncorrelated runners or locations.
- Permissions elevated right before publishing or deploying.

Correlate identity events with workflow run ID, runner ID, artifact digest, and deployment ID. Do not rely solely on account names; use principal ID, token issuer, audience, and resource scope.

## 8. Indicators of Dependency or Package Compromise

Dependencies can be replaced at the registry, packages can be hijacked, or lockfiles can be altered to pull code from other sources.

Indicators:

- Package versions change outside an approved pull request.
- Lockfile digests or integrity fields differ from the baseline.
- Dependencies are downloaded from unapproved registries/domains.
- Unusual changes in package metadata, maintainers, or signing identities.
- A new version appears without corresponding release provenance.
- Install scripts or new plugins begin generating unusual network egress.
- Caches return packages with digests differing from the authoritative source.
- Package archives contain unexpected executables or configuration files.
- Base image tags point to new digests outside the update schedule.
- Build output changes even though source and declared dependencies remain unchanged.
- Actions or reusable workflows are referenced by mutable tags instead of pinned revisions.

Do not treat version pinning as sufficient. Verify digests and registry sources. If a package is suspected of tampering, stop using the affected version, preserve a copy for investigation, and determine which artifacts were built from that dependency.

## 9. Indicators of Artifact or Registry Tampering

Artifacts are the objects that get deployed; unauthorized modifications can turn a legitimate release into something else.

Indicators:

- Digest differs from the build output or release record.
- Tag is overwritten or moved to a different digest.
- Artifact is uploaded by a principal other than an authorized publisher.
- Artifact is published before security gates complete.
- Signature is missing, invalid, or has the wrong signer identity.
- Provenance subject does not match the digest.
- Provenance points to an unauthorized repository, commit, or builder.
- SBOM or scan results do not correspond to the artifact digest.
- Artifacts are deleted, replaced, or promoted outside the workflow.
- Packages/images are created outside recorded build times.
- Registry audit logs show gaps or unusual policy changes.

If digests do not match, never deploy the artifact to "test it out." Keep the artifact in quarantine, retrieve metadata independently, and verify the source. Do not use tags to recover if tags may have been overwritten; trace via digests and audit events.

## 10. Indicators of Signing Service and Provenance Abuse

Signing services can become a privilege escalation point in the supply chain. Monitor:

- Sign requests from unauthorized workflows, repositories, or environments.
- An unusually high number of distinct digests signed in a short interval.
- Signing identity does not match the release workflow.
- Keys used outside normal hours or regions.
- Changes to trust roots, issuer allowlists, or certificate policies.
- Attestations missing required source, builder, or invocation metadata.
- Provenance issued from untrusted self-managed runners.
- Gaps in transparency logs or signing audits.
- Keys disabled/rotated yet requests continue or old artifacts remain accepted.
- Artifacts signed without corresponding scan/gate evidence.

A valid signature does not rule out compromise. If a signer or signing service is abused, determine when it began, all digests signed, and all related deployments. Revoke trust by policy rather than merely removing a key from a workflow.

## 11. Anomalous Indicators in Deployment and Runtime

A pipeline can be tampered with at the deployment step even when builds and signatures are valid. Monitor:

- Deployments without approval or change references.
- Deployment targets, namespaces, accounts, or regions differing from expectations.
- Runtime image digests not matching the release record.
- Rollouts initiated by unfamiliar principals or workflows.
- Manifests, Helm values, or Terraform plans modified outside review.
- Admission policies disabled or bypassed.
- Workloads receiving higher service accounts or privileges than baseline.
- Runtime images pulled from unapproved registries.
- Unusual rollback or scaling events.
- Deployments occurring outside release windows or immediately after IAM changes.
- Cloud APIs recording resources modified directly outside the pipeline.
- Deployment controllers or agents modified.

Compare actual running digests against digests verified prior to deployment. If runtime drift occurs, determine whether it originated from the pipeline, an operator, a controller, or direct manipulation via a cloud console/API.

## 12. Indicators from Network and Process Behavior

Network telemetry can help identify abused runners or build scripts. Focus on deviations from defined job requirements.

Indicators:

- Egress to domains/IPs not on the dependency or service allowlist.
- Connections to metadata endpoints from jobs that do not require cloud identity.
- Access to clusters, databases, or control planes from build runners.
- DNS queries anomalous relative to the toolchain and package sources.
- Large data uploads uncorrelated with artifact publishing.
- Processes opening sockets or invoking executables outside the baseline.
- Jobs downloading scripts/tools from unpinned or unapproved URLs.
- Runners accessing registries different from declared registries.
- Persistent connections remaining open after the workflow finishes.

Network anomalies must be tied to process, user, runner, job, and timestamp. An unfamiliar IP or domain alone is inconclusive; check proxies, mirrors, CDNs, and newly approved services. Do not dismiss anomalous egress merely because the TLS connection succeeded.

## 13. Indicators of Log Disruption or Tampering

Telemetry gaps can conceal intrusion activity. Monitor:

- Logging disabled or collector configurations modified.
- Runners stopping heartbeats while jobs are active.
- Missing event sequences or unusually skewed timestamps.
- Missing expected events in source control, cloud, or registry audit logs.
- Changes to storage retention, object locks, or bucket policies.
- Delete/overwrite attempts or unusual bulk exports.
- Collectors receiving delayed batches of events after a gap.
- Unverifiable hash chains, signatures, or anchors.
- A log source suddenly dropping in volume or changing schema.
- Jobs reporting success without corresponding step logs or artifact metadata.

Do not interpret "no logs" as "no activity." Record a telemetry gap as an independent finding, identifying the timeframe, source, and decisions made during that interval.

## 14. Correlating Multiple Signals Rather Than Single Alerts

Detection is stronger when combining multiple events tied to the same run, principal, runner, or artifact.

Examples of sequences worth investigating:

| Combined Signals | Possibility to Check |
|---|---|
| Workflow permissions increased + new runner + off-schedule signing request | Release path may be hijacked |
| Lockfile changed + unfamiliar package source + build output digest changed | Dependency may have been replaced |
| Unusual runner egress + secret manager access + log gap | Credentials may have been harvested and traces reduced |
| Registry overwrite + signature mismatch + different deploy digest | Artifact may have been altered post-gate |
| Branch protection weakened + new release tag + missing approval | Release may have bypassed review |
| Unfamiliar provenance builder + artifact promoted to production | Artifact may come from an untrusted build |
| Role binding elevated + off-schedule deploy + runtime image drift | Deployment identity or control plane may be abused |

Use correlation IDs, run IDs, commit SHAs, runner IDs, principal IDs, and artifact digests to link events. Set appropriate thresholds and time windows to avoid linking unrelated events.

## 15. Assessing Severity and Impact Scope

Triage should classify incidents based on assets, privileges, blast radius potential, and evidence.

Factors:

- Are production systems, signing keys, or cloud administrators involved?
- Were real credentials accessed or used?
- Were any artifacts published or deployed?
- Can the exact commit, digest, and runner be identified?
- Is there evidence that source, packages, or builders were modified?
- Is the scope limited to a single job or multiple repositories/runners?
- Are there signs of persistence or access outside job execution windows?
- Is telemetry sufficient to determine the scope?
- Is there impact on customers, data, or services?

Operational classification examples:

- **Critical:** signing key/production identity compromised; malicious artifact may have been deployed; production control plane controlled.
- **High:** privileged runner suspected of compromise; package or release artifact altered; deploy workflow modified outside approval.
- **Medium:** narrow-scope anomalous change with no evidence yet of credential/artifact abuse.
- **Low/Informational:** baseline deviation explained with a valid change record.

Final severity must follow the organization's incident policy. When scope is unclear but production or signing privileges are involved, take a conservative stance and open an investigation.

## 16. Initial Response When Indicators of Compromise Are Detected

When credible indicators appear, do not continue releasing just to confirm suspicions. Follow the initial procedure:

1. Create an incident/case ID and record the time of detection.
2. Identify the related repository, workflow, run, runner, principal, and artifact.
3. Preserve logs, audits, metadata, and artifacts according to procedure.
4. Assess whether the pipeline or credentials are still actively being abused.
5. Pause at-risk workflows/releases under the incident team's authority.
6. Isolate suspected runners or principals.
7. Revoke or restrict at-risk credentials.
8. Block suspected artifacts/digests from promotion/deployment.
9. Notify owners and the incident commander per procedure.
10. Document all containment actions and approvers.

Do not delete runners, workspaces, or artifacts before determining what needs to be preserved. If processes must be stopped to limit impact, record the decision and timestamp before executing where feasible.

## 17. Isolating Runners and Preserving State

A runner suspected of compromise must be removed from the pool accepting new jobs. Isolation methods depend on severity and evidence-preservation requirements.

Common steps:

- Disable runner registration or mark offline via the control plane.
- Prevent the runner from picking up new jobs.
- Isolate networking according to incident procedures.
- Collect the runner ID, image digest, agent version, and job history.
- Preserve disk snapshots, process metadata, and relevant logs as needed.
- Record associated containers, workspaces, caches, and volumes.
- Collect outbound connection and DNS/proxy evidence.
- Inspect runner credentials, service accounts, and roles.
- Do not reuse the host for trusted builds before reimaging.
- Replace the runner with a verified clean image.

If an ephemeral runner has already been destroyed, collect logs from the control plane, cloud audits, artifact metadata, and network telemetry. A runner's disappearance does not mean the risk has been eliminated; credentials or artifacts generated earlier may still be affected.

## 18. Handling Potentially Exposed Credentials and Identities

When a runner or workflow is suspected of compromise, assume credentials may have been read or used.

Determine:

- Which secrets were provided to the job and steps.
- Which tokens were minted and their expiration times.
- Which OIDC roles were assumed.
- Which registry, signing, cloud, and deployment APIs were accessed.
- Which service accounts have inherited permissions.
- Whether static credentials exist in files, caches, or workspaces.

Actions may include:

- Revoking active tokens/sessions.
- Rotating suspected exposed secrets and keys.
- Disabling or restricting roles.
- Revoking signing identities or updating trust policies.
- Auditing access logs and anomalous behavior.
- Issuing new credentials following least privilege.
- Verifying that old credentials are denied.

Do not merely delete a secret from a workflow. If a credential may have been read, treat it as potentially copied and perform revocation/rotation according to procedure. Maintain a mapping between credential IDs, owners, and revocation timestamps; never record secret values in incident records.

## 19. Quarantining Suspected Compromised Packages, Artifacts, and Releases

If a dependency or artifact shows signs of tampering, prevent it from advancing through the pipeline.

Execute:

1. Record package coordinates, version, registry, and digest.
2. Record related artifact digest, tag, signature, and provenance.
3. Block promotion/deployment by digest or namespace.
4. Preserve a copy for investigation in an isolated store.
5. Verify the source registry, publisher identity, and release metadata.
6. Find build runs and repositories that consumed the package/artifact.
7. Identify downstream artifacts built from that dependency.
8. Check deployments that received affected digests.
9. Rebuild from verified sources/dependencies.
10. Publish new artifacts and re-sign/re-attest.
11. Mark old digests as unacceptable.

Do not merely delete tags or package metadata. Copies may remain in caches, mirrors, regional registries, or machines that pulled them. Trace by digest and coordinate with registry owners on revocation procedures.

## 20. Determining Blast Radius from Dependency to Production

A compromised package can affect multiple repositories and artifacts. Build an impact graph rather than looking only at the job where detection first occurred.

Query by:

- Package name/version/digest.
- Lockfiles and dependency graphs.
- Base image digests.
- Build run IDs and builder identities.
- Artifact digests and provenance.
- Registry upload/download events.
- Deployment IDs and runtime image digests.
- Repositories, branches, and release windows.
- Runner pools and cache namespaces.
- Signing identities and attestation records.

Identify unreleased artifacts, published artifacts, promoted artifacts, and running workloads. Explicitly document unverified scope caused by missing logs or metadata. If a telemetry source has gaps, do not assume no events occurred during that window.

## 21. Evidence Preservation and Chain of Custody

Evidence must be kept intact so investigations are reproducible.

Typical items to collect:

- Source commits, diffs, reviews, and repository audits.
- Workflow revisions, run metadata, and job logs.
- Runner images, snapshots, process, and network evidence.
- IAM/OIDC/secret manager access logs.
- Dependency packages and digests.
- Artifacts, signatures, provenance, and SBOMs.
- Registry upload/download/overwrite events.
- Deployment approvals, manifests, and runtime digests.
- Exception/policy decisions and audits.
- Timelines, correlation IDs, and incident actions.

For each piece of evidence, record the source, collector, timestamp, timezone, tool/version, digest, storage location, and all copy/transformation actions. Store raw evidence in restricted-access locations with immutable retention where available. Perform analysis on copies; redacted or normalized versions must be labeled as derived evidence with their digests linked to the original.

## 22. Verifying Evidence Integrity

Whenever possible, compute digests immediately after collection and compare against source metadata. For event streams or log archives, verify sequences, signatures, hash chains, or transparency anchors as designed.

Check:

- Do files match expected sizes and formats?
- Do digests match independent metadata?
- Are source and ingest timestamps consistent?
- Are there event gaps or truncated records?
- Is evidence stored in immutable storage?
- Who has read, write, delete, or retention-change permissions?
- Are there independent copies or backups?
- Did analysis tools modify raw files?

A hash confirms content has not changed relative to a reference digest; it does not by itself prove the original content was authentic. Combine creation source, audit events, signatures, and chain of custody to assess trustworthiness.

## 23. Restoring the Pipeline from a Clean State

Do not return a suspected compromised runner or workflow to service merely by deleting suspicious files. Rebuild from verified sources.

Recovery steps:

- Reimage runners from signed, approved images.
- Replace or verify agents, toolchains, and deployment tools.
- Restore workflows/policies from reviewed revisions.
- Rotate credentials and update trust policies.
- Verify dependencies from trusted registries and digests.
- Rebuild artifacts in a clean, trusted builder.
- Generate new SBOMs, provenance, and signatures.
- Run all required security gates.
- Compare artifact digests and results against baselines/release records.
- Reopen publish/deploy only when approved by the incident owner.

If the control plane or signing service was affected, restore the trust root and policies before trusting new artifacts. Do not use signatures from identities that have not been re-verified.

## 24. Post-Recovery Verification and Heightened Monitoring

After recovery, prove that intrusion paths have been eliminated and the pipeline operates from a trusted state.

Verify:

- New runners use verified images/versions.
- No anomalous processes, accounts, keys, or scheduled tasks remain.
- Workflow permissions have returned to baseline.
- Branch protection, approvals, and required checks are restored.
- OIDC trust policies accept only authorized workflows/jobs.
- Old secrets are revoked; new credentials have appropriate scopes/TTLs.
- Dependency and artifact digests are verified.
- Signatures/provenance bind to the correct source and builder.
- Registries no longer promote blocked digests.
- Runtime deployments use approved digests.
- Logs/telemetry are complete and collectors are operational.
- Detection rules are updated from confirmed indicators.

Maintain heightened monitoring for a duration determined by the incident commander and security owner. Monitor new runners, signing requests, package downloads, role assumptions, and deployment events. Close the incident only when evidence demonstrates that containment, eradication, and recovery criteria are met.

## 25. Runbook by Indicator Type

The table below helps translate alerts into initial triage steps:

| Indicator | First Checks | Prudent Action |
|---|---|---|
| Workflow permission changed | Diff, actor, approval, latest runs | Pause releases if production permissions were expanded without authorization |
| Unfamiliar runner or image changed | Runner ID, image digest, registration audit | Quarantine runner and preserve evidence |
| Anomalous token/role | Issuer, audience, subject, resource audit | Revoke token/role if signs of abuse exist |
| Package digest mismatch | Lockfile, registry metadata, cache, and consumer builds | Block package/digest and identify downstream impact |
| Invalid artifact signature/provenance | Digest, signer identity, builder, and source claims | Quarantine artifact, block deployment |
| Registry overwrite/delete | Principal, timestamp, digest, and promotion record | Lock related write permissions and retain audits |
| Off-approval deployment | Deployment ID, approver, principal, runtime digest | Stop rollout or isolate workload per incident policy |
| Log gap or retention change | Collector health, control-plane audit, storage policy | Preserve alternative sources and investigate tampering |
| Unusual egress from runner | Process, destination, job context, and network flows | Isolate runner if unexplained |

Runbooks must designate owners, escalation paths, decision authority, and incident response contacts. Do not automatically execute destructive actions or delete evidence based solely on an unverified alert.

## 26. Testing Detections and Exercises

Detections should be tested periodically using synthetic data and scenarios that do not impact production.

Test cases:

- Modify workflow permissions in a test branch and verify alerting.
- Register a test runner outside the standard pool and verify detection.
- Use a test package with a digest differing from baseline to test quarantine.
- Generate a test artifact missing provenance to verify gate enforcement.
- Use an OIDC identity not on the allowlist to verify denial.
- Simulate log collector disconnection and verify telemetry-gap alerting.
- Simulate artifact tag modification in a test registry.
- Create a test deployment without approval to verify policy enforcement.
- Verify alerts contain sufficient run ID, principal, runner, and digest context for triage.
- Practice evidence collection, runner isolation, and recovery from clean images.

Do not use production secrets, signing keys, or real suspected compromised artifacts to run exercises. Record expected results, actual results, detection latency, and gaps in runbooks.

## 27. Metrics for Assessing Detection and Response Capability

Operational metrics:

- Percentage of repositories, workflows, runners, and registries monitored.
- Percentage of events containing principal ID, run ID, and artifact digest.
- Mean time to detect (MTTD) by incident type.
- Mean time to contain (MTTC) and credential revocation time.
- Time from package alert to downstream artifact identification.
- Percentage of releases with verified signatures/provenance.
- Percentage of runner images and workflow revisions matching baseline.
- Number of telemetry gaps and log restoration time.
- Percentage of alerts triaged with an owner and conclusion.
- Exercise pass rate and number of open detection gaps.
- Number of artifacts/deployments accurately blocked by policy.
- False positive count and rate of reviewed alert tuning.

Do not optimize by reducing alert volume or closing incidents prematurely. Evaluate quality based on coverage, accuracy, ability to correlate evidence, and preventing untrusted artifacts from reaching production.

## 28. Common Mistakes

- **Monitoring only build failures:** misses permission, runner, registry, and deployment changes.
- **Having no baseline:** makes it hard to distinguish legitimate migrations from anomalous behavior.
- **Assuming protected branches are sufficient:** workflow or token policies can still be modified.
- **Assuming ephemeral runners cannot be compromised:** credentials and artifacts they produce can still be affected.
- **Checking only package versions:** ignores digests and registry sources.
- **Assuming a valid signature means an artifact is safe:** signers or builders can be abused.
- **Deleting runners immediately:** destroys evidence needed for investigation.
- **Rotating secrets without tracing:** misses related credentials and actions that already occurred.
- **Deleting only artifact tags:** copies remain in caches, mirrors, or deployments.
- **Ignoring log gaps:** attackers may have degraded telemetry.
- **Restoring unverified old workflows:** reintroduces tampered configurations into the pipeline.
- **Not checking runtime digests:** actually deployed artifacts may differ from approved artifacts.

## 29. Completion Criteria for a Cycle of Detecting and Handling Pipeline Compromise Indicators

A process can be considered baseline-ready when:

1. Source, control plane, runner, identity, dependency, artifact, registry, and deployment domains are inventoried.
2. Baselines for workflows, runner images, permissions, signers, and package sources are managed.
3. Changes to permissions, policies, workflows, and runners are audited.
4. Detections exist for credential misuse, package digest mismatches, and artifact provenance failures.
5. Network, process, and telemetry gaps are monitored.
6. Alerts include principal, run ID, commit SHA, runner ID, and artifact digest.
7. Multiple signals can be correlated by release and trust boundary.
8. Severity/triage and escalation procedures exist.
9. Suspected compromised runners can be isolated while preserving necessary evidence.
10. Affected credentials and identities are revoked/rotated and audits inspected.
11. Suspected tampered packages/artifacts are quarantined and traced downstream.
12. Evidence has digests, sources, collectors, and chain of custody.
13. Pipelines are restored from verified runner images, workflows, dependencies, and trust roots.
14. New artifacts have valid signatures/provenance and scan results.
15. Runtime deployments match approved digests.
16. Detections and runbooks are tested via safe exercises.

If telemetry is missing or sources cannot be verified, document the gaps and expand the investigation. Do not conclude a pipeline is clean solely due to the absence of alerts; demonstrate that critical log sources and controls were operational during the relevant timeframe.

## 30. Frameworks and Reference Documents

The following documents support detecting and responding to software supply chain incidents:

- **NIST SP 800-61 Rev. 2, Computer Security Incident Handling Guide:** preparation, detection, analysis, containment, eradication, and recovery.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** protecting source, build, and release.
- **SLSA:** provenance, builder identity, and build process assurance.
- **in-toto Attestation Framework:** evidence for steps in the software supply chain.
- **OWASP CI/CD Security Cheat Sheet:** pipeline, runner, credential, and artifact risks.
- **MITRE ATT&CK:** techniques and behaviors related to credential access, persistence, and execution; used to build environment-specific detections.
- **CISA Secure Software Development guidance:** practices for reducing software supply chain risk.
- **NIST SP 800-53 Rev. 5:** audit, access control, incident response, and configuration management.

Event names, log fields, and detection capabilities depend on the CI/CD platform, cloud provider, and tool versions. Build baselines tailored to your actual environment, verify event sources, and practice safe scenario drills. The goal is early detection of unauthorized changes in pipelines, runners, or packages, linking indicators to affected artifacts and deployments, and recovering from a verified state.
