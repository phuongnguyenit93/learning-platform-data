# Handling Exposed Secrets Before Cleaning Copies and History

When a secret appears in Git, logs, runner images, or artifacts, the top priority is preventing that credential from continuing to be used. Deleting files from the current branch or rewriting Git history does not revoke the permissions the secret represents. As long as copies exist, anyone holding a copy can still attempt to use the credential while it remains valid. Therefore, incident response must prioritize revoking or rotating the secret, limiting pipeline and target system impact, and only then cleaning up copies and history.

Secrets can be passwords, access keys, tokens, artifact signing private keys, SSH keys, client certificates, or connection strings. Each type has different revocation mechanics. A token may be invalidated immediately at the issuing service; a signing private key may require replacing the key pair, updating trust stores, and re-evaluating issued signatures; a shared password may require changing at the target system and updating every consumer. No single delete command resolves every case.

This lesson presents prioritized incident handling: identifying secret type and scope, revoking or replacing credentials, isolating affected pipelines and resources, checking for signs of abuse, cleaning Git/images/artifacts/logs/backups, verifying post-remediation state, and preventing recurrence. The goal is rapidly curbing usability of the exposed credential while preserving sufficient evidence for investigation.

## 1. Understanding Secret Exposure Incidents

Secret exposure occurs when a value capable of granting access or revealing sensitive data reaches an unauthorized location. Incidents can stem from accidental commits, debug logs, image layers, overly broad artifact packaging, shared caches, leftover temporary files, or overly broad read permissions. Proof that an attacker used the credential is not required to declare an incident: the secret sitting in a copy outside controlled boundaries is enough to initiate assessment and mitigation.

Distinguishing three states helps coordinate response:

| State | Description | Priority Action |
|---|---|---|
| Suspected exposure | Signs a secret appeared, yet not confirmed real or scope unknown | Preserve evidence, safely verify data type, and prepare revocation |
| Confirmed exposure | Real credential appeared in an unauthorized location or accessible to wrong parties | Revoke/rotate, restrict permissions, and isolate copies |
| Signs of abuse | Logs or target systems show the credential was used unexpectedly | Handle as unauthorized access incident; expand investigation and target system response |

Do not delay revocation just to finish analyzing every copy. Investigation can run in parallel, yet credentials with high privileges, long lifetimes, or broad access scopes must be disabled early. If immediate revocation risks disrupting critical systems, service owners must choose a controlled replacement: create a new credential, migrate consumers to the new credential, and revoke the old credential within a short defined window. Exceptions require an accountable owner and an end time.

## 2. Response Order: Credentials First, Copies Second

A file deleted from a repository can still exist in old commits, forks, clones, mirrors, backups, or caches. A new image without the secret still does not remove old layers already pushed to a registry. An artifact deleted from a download page may remain in object storage, user downloads, or backups. Hence, data cleanup is necessary yet does not invalidate the old credential.

Typical priority order:

1. Identify the secret, target systems, owner, and potentially affected permissions.
2. Revoke or rotate the credential, or roll out a narrowly scoped replacement credential and revoke the old version.
3. Stop or restrict jobs that could continue spreading the secret; block affected artifacts from release or deployment.
4. Inspect access logs and anomalous activity on target systems.
5. List all copies and storage locations, then clean them in order of risk.
6. Verify copies are handled, the old credential no longer works, and pipelines operate using the new credential.
7. Review root cause and add controls to prevent recurrence.

```mermaid
flowchart TD
    A[Detect potentially exposed secret] --> B[Identify secret type and target systems]
    B --> C{Can credential be used?}
    C -- Yes or unclear --> D[Revoke or rotate immediately]
    C -- No --> E[Verify evidence and scope]
    E --> D
    D --> F[Isolate related pipelines and artifacts]
    F --> G[Check logs and signs of abuse]
    G --> H[Inventory copies]
    H --> I[Clean Git, images, artifacts, caches, and logs]
    I --> J[Verify old credential invalidated and copies handled]
    J --> K[Recover pipelines and improve controls]
```

This diagram shows a general flow. For signing keys, certificates, or broadly dependent credentials, add steps to evaluate signatures, trust chains, and consumers before publishing new artifacts. For incidents showing signs of abuse, expand the target-system investigation branch immediately after revocation.

## 3. Identifying Secret Type and Blast Radius

Before altering systems, gather enough information to select the right revocation action. Never copy secret values into tickets, chats, investigation logs, or reports. Use secret names, credential IDs, fingerprints, key IDs, masked identifiers, or locations of appearance.

Minimum information to collect:

- Credential type: token, password, API key, private key, certificate, cookie, or connection string.
- Issuing system and target systems accepting the credential.
- Technical owner and team responsible for revocation.
- Credential permissions: read, write, sign, deploy, admin, or data access.
- Possible start time of exposure, detection time, and credential lifetime.
- Related repository, commit, branch, tag, workflow, run ID, or job.
- Discovery location: Git history, logs, images, artifacts, caches, temporary files, or backups.
- Releases, environments, or services that may have used the credential.

Scope must be evaluated by both permissions and reach. A token reading a single package may have less impact than a cloud admin key, yet can still expose private source code or packages. A signing key may read no data yet forge signatures causing fake artifacts to be trusted. Never judge severity solely by token name or lifetime.

If you do not yet know which system a credential belongs to, investigate using safe metadata: variable names, file paths, issuers, key IDs, hostnames, or secret manager names. Avoid submitting values to external checking services. If a value must be verified, use approved internal tools or procedures so no extra copies are created.

## 4. Prioritizing Revocation or Rotation by Credential Type

Each secret type has its own revocation procedure. The following table gives general guidance; exact actions depend on the credential-issuing system.

| Secret Type | Priority Action | Post-Revocation Check |
|---|---|---|
| API token or access token | Revoke token/session; if unsupported, disable client/key or reduce permissions then replace | Old requests are rejected; new token has only needed scope/resources |
| Cloud access key | Disable old key; migrate workloads to roles or short-lived new keys | No activity remains using old key; new role has narrow permissions |
| Password or database credential | Change password, update secret manager and connection pools/consumers | Login with old password fails; legitimate consumers connect with new value |
| SSH private key | Remove corresponding public key from `authorized_keys` or trust system; generate new key pair | Old key fails authentication across all related hosts |
| TLS/client certificate | Revoke certificate or replace key pair/certificate; update trust and consumers | Old certificate is rejected per policy and new certificate works |
| Private signing key | Retire key, replace key in KMS/HSM, update verifiers/trust policies, and assess signed artifacts | Only new signer is accepted; older artifacts are clearly triaged |
| Cookie/session token | Invalidate sessions or signing keys per service capabilities; force re-login where needed | Old sessions are no longer accepted |
| Package registry token | Revoke token, create separate read/write tokens per repository | Old token is rejected; pipeline accesses only permitted namespaces |

If a system does not support individual revocation, you may need to disable the client, rotate signing keys, or alter acceptance policies. Assess impact on legitimate consumers and perform a controlled transition, while setting a short deadline for the transition window. Never leave old and new credentials holding broad permissions indefinitely.

## 5. Immediate Actions in Running Pipelines

Once confirmed a secret may be exposed, prevent jobs from continuing to use or spread it. Depending on the scenario, actions may include pausing release workflows, disabling secret mappings, locking registry write permissions, canceling pending runs, stopping runners, or quarantining artifacts.

Points to check:

- Do running jobs currently hold the secret in environment variables, temporary files, or processes?
- Can other jobs receive the secret via outputs, caches, workspaces, or artifacts?
- Which workflows have permission to access that secret, including shared workflows or scheduled jobs?
- Are any builds or deploys queued to use affected artifacts?
- Which runners were built from images containing the secret or ran jobs that could have leaked it?
- Does the registry allow overwriting tags or pulling affected artifacts?

Canceling jobs can stop some subsequent actions yet does not guarantee credentials vanished from processes, logs, or filesystems. Thus, revoke credentials at target systems and inspect copies. For self-managed runners, you may need to isolate hosts or destroy runners to stop further access, while preserving logs and metadata needed for investigation.

Do not immediately wipe every workspace or runner before identifying evidence to keep. If host compromise is suspected, prioritize network isolation, record machine IDs, images, runs, and timestamps; forensic collection should follow organizational procedures. Preserving evidence must never delay revoking usable credentials.

## 6. Checking for Signs the Credential Was Used

A secret appearing in an unauthorized place does not prove unauthorized access occurred, nor can you assume it went unused. After revocation or during credential cutover, inspect target system logs from the earliest possible exposure time through invalidation.

Look for signs:

- Logins from unusual IP addresses, geographic regions, devices, or user agents.
- API calls outside normal hours, repositories, namespaces, or environments.
- Creation of new tokens, permission changes, added keys, policy edits, or newly created principals.
- Bulk reads of packages, artifacts, objects, or data unrelated to the job's task.
- Tag overwrites, package deletions, unfamiliar artifact publishes, or release config changes.
- Off-schedule deployments, manifest modifications, or unapproved resource updates.
- Usage of old credentials after jobs supposedly ended.

Correlate target system logs with run IDs, workflows, actors, subjects, principals, session IDs, and artifact digests. Do not filter solely by username; credentials may be used by automation and logs may show service principals. If anomalous activity is found, expand the incident to affected data systems or environments, revoke related credentials, and assess artifact integrity.

## 7. Cleaning Secrets from Git and Repository History

Once the old credential is invalidated, clean the repository to reduce the risk of others accidentally retrieving secrets from history. Remove the secret from current files, replacing it with secret manager references or placeholders. Then evaluate whether Git history needs rewriting.

General steps:

1. Identify repositories, branches, tags, commits, and pull requests containing the secret.
2. Revoke the credential before rewriting history.
3. Replace file contents with non-sensitive configuration or logical secret references.
4. Use an organization-approved history rewriting tool to strip data from affected commits.
5. Force-push authorized refs under a coordinated plan.
6. Notify contributors, automation, mirrors, and consumers needing to re-sync repositories.
7. Require fresh clones or cleaning old clones per instructions; avoid merging old branches that could reintroduce secret-bearing commits.
8. Re-check branches, tags, and history from the updated repository source.

History rewriting impacts commit SHAs and references. Coordinate with repository users, control force-push permissions, and identify protected branches. Never rewrite history casually while credentials remain valid: old clones, forks, or mirrors can still hold secret values.

Workflows using history rewriting tools such as `git filter-repo` must be prepared on a separate working clone with replacement patterns containing no real secrets. Never put secret values in command lines, shared scripts, or logs. After rewriting, verify with internal secret scanners and inspect required refs. If the repository has forks or clones outside organizational control, document clearly that complete copy deletion cannot be guaranteed; credential revocation is the decisive measure invalidating them.

## 8. Cleaning Forks, Clones, Mirrors, and Other Git Copies

The central repository is not the only place storing history. Contributors may have cloned the repository; forks may belong to other organizations; mirrors and backups may sync old commits. After history rewriting, these copies do not vanish automatically.

Inventory places that may hold secret-bearing commits:

- Internal forks within the same organization and external forks.
- Clones on developer machines, runners, build machines, and admin hosts.
- Git mirrors, repository archives, and secondary code hosting services.
- Pull request refs, merge refs, patches, bundles, and export files.
- Backups, snapshots, and archives governed by data retention periods.
- Caches or workspaces built from old commits.

For copies owned by the organization, require deletion or re-syncing per procedure. For external forks or personal clones, deletion rights may not exist; notify owners and rely on credential revocation to reduce risk. For immutable backups, do not alter outside retention policies; mark the affected scope, restrict access, and ensure old secrets are invalidated. Record which copies were handled, which could not be verified, and expected retention dates.

## 9. Cleaning Container Images and Layers

If a secret ever entered a container image, deleting the file in the Dockerfile and rebuilding does not clean the old image. Old layers remain accessible by digest, tag, cache, registry mirror, or prior pulls. Handle every image and layer that may contain the secret.

Reference procedure:

1. Identify affected image repositories, tags, digests, build runs, and Dockerfile revisions.
2. Revoke the credential first; if a signing private key was exposed, stop trusting the old signer and evaluate related signatures.
3. Block pipelines and deployments from using affected digests or tags.
4. Delete or quarantine tags and manifests per registry capabilities; check retention, replication, and caches.
5. Rebuild the image from a clean commit, inspected build context, and proper secret mounts.
6. Scan the new image, all layers, history, configs, and metadata to confirm no secrets remain.
7. Publish the new digest, sign with a valid identity/key, and update deployments to reference the new digest.
8. Record old images, new digests, scan results, and remaining storage locations.

Deleting a tag does not necessarily delete layer blobs immediately. Registries may retain blobs due to references from other manifests, replication, or retention policies. Local pulls may also remain. Verify actual deletion behavior with the registry provider and restrict access to old images while awaiting garbage collection.

## 10. Cleaning Artifacts, Packages, and Registries

Artifacts can exist in CI artifact stores, package registries, object storage, CDNs, caches, and downloaders' machines. A package may have been copied to staging, production, or partners. Therefore, identify by digest or ID rather than solely by filename.

Actions to consider:

- Mark affected artifacts as revoked/quarantined if supported by the registry.
- Delete or restrict access to artifacts per policy; avoid blindly deleting releases needed for investigation.
- Invalidate download links or access tokens that could continue distributing the artifact.
- Determine where the artifact was downloaded, cached, or deployed.
- Rebuild artifacts from verified commits using build processes that keep secrets out of packages.
- Scan file trees, nested archives, manifests, SBOMs, and metadata before republishing.
- Re-sign new artifacts and update release manifests or deployment references.

If deployed artifacts contain runtime secrets, merely deleting artifacts from registries does not remove secrets from running machines. Revoke credentials and update workloads so they retrieve new secrets from runtime secret managers. If artifacts held signing private keys or build tokens, determine whether those values could be extracted and used against other systems.

## 11. Cleaning Caches, Workspaces, and Temporary Files

Caches and workspaces are often overlooked because they are treated as temporary data. On self-hosted or reused runners, credential files can persist after jobs. Caches may be shared across branches or repositories, letting secrets cross into another trust domain.

Inspect locations:

- Job workspaces and checkout directories.
- Runner account home directories.
- Caches for package managers, compilers, Docker/BuildKit, and CI tools.
- Temporary directories, socket files, credential helpers, and dynamically generated config files.
- Volumes mounted into runners, build containers, or service containers.
- Snapshots, disk images, or VM templates created from machines that held secrets.

For ephemeral runners, destroy machines or containers per lifecycle after preserving needed metadata. For long-lived runners, isolate, inspect, and rebuild from clean images if suspected. Purge affected caches or change cache keys to prevent restoring old data; also partition read/write permissions so untrusted jobs cannot poison release job caches.

Never run file deletion commands based on paths taken from payloads. Cleanup must anchor to system-defined workspace or cache roots. Avoid broad wildcards that could delete out-of-scope data or destroy needed evidence.

## 12. Cleaning Logs, Traces, and Reports

Logs can be stored across multiple systems and replicated to analytics stores. Secrets can appear in command lines, environment variables, HTTP headers, stack traces, URLs, package manager output, or debug dumps. Post-write masking does not guarantee transformed values are fully masked.

When a secret is found in logs:

1. Revoke or rotate the credential.
2. Identify log streams, run IDs, time windows, indexes, exports, and forwarding destinations.
3. Restrict access or quarantine records per platform capabilities.
4. Scrub or delete data according to retention policies and investigative requirements.
5. Check dashboards, alerts, tickets, traces, and reports quoting those logs.
6. Fix commands/scripts/loggers so sensitive content is not regenerated.

Some logs carry retention requirements or immutability. Do not modify audit logs outside governance procedures; restrict access, label the incident, and handle per policy. If logs are copied to SIEMs or data lakes, identify ingest pipelines and retention to know where copies remain. Never enter secret values into search queries if systems record query histories.

## 13. Assessing Exposed Secrets in SBOMs, Provenance, and Signatures

Release metadata can contain sensitive data if build scripts place tokens in URLs, parameters, or annotations. SBOMs and provenance should contain no secret values, yet during incident handling also inspect metadata and attestation files stored alongside artifacts.

If a signing private key is exposed, the impact differs from ordinary access tokens. Anyone holding the key can sign forged artifacts that verifiers accept as long as trust policies still trust that key. Steps required:

- Retire the affected signing key and update KMS/HSM or signer identities.
- Update trust stores, certificate chains, or policies to reject the old signer where appropriate.
- Identify the timeframe when the key could have been exposed and artifacts signed in that window.
- Triage artifacts by digest, signing time, builder, and provenance; do not assume every old signature is malicious.
- Re-sign verified artifacts with the new key and publish appropriate revocation or trust status information.
- Verify that verifiers, registries, and deployment systems enforce the new policy.

If only a package read token was exposed, rotating signing keys may be unnecessary. Choose measures matching the secret type and actual permissions, avoiding broader trust-root changes than necessary without cause.

## 14. Recovering Pipelines with New Credentials

Once the old credential is revoked and spread points are controlled, restore pipelines using new credentials. New credentials should have narrower permissions where possible, bind to exact workflows and environments, and carry owners and rotation schedules.

Before re-enabling workflows:

- Confirm the secret manager holds the new value and policy grants access only to needed jobs.
- Update consumers, runners, or applications in sequence to avoid unnecessary downtime.
- Confirm the old token/credential is rejected at target systems.
- Test with non-releasing jobs to confirm authentication and least privilege.
- Rebuild artifacts from verified commits; scan for secrets and verify digests/provenance.
- Re-enable publish/deploy only after gates and approvals pass.
- Monitor logs post-recovery to spot jobs still using old credentials or anomalous behavior.

Never place new credentials into Git, images, or artifacts as a quick fix. If an application requires a config file, create a temporary file at runtime with restricted permissions and ensure it is neither packaged nor cached.

## 15. Preserving Evidence and Documenting Decisions

Secret exposure response requires enough evidence to understand what happened and prove the credential was handled. Evidence must be collected without creating extra secret copies. Never paste real tokens into incident tickets or send them over regular chat channels.

Record:

- Incident ID, coordinator, detection timestamp, and alert source.
- Secret type, masked ID/fingerprint, and owner; never record the value.
- Issuing system, target systems, permissions, and credential lifetime.
- Affected locations, commits, image digests, artifact IDs, or log streams.
- Revocation/rotation timestamp, operator, and verification result.
- Reviewed access logs, timeframe, and signs of abuse.
- Handled copies, copies unable to be deleted, and justification.
- New artifacts, digests, provenance, scan results, and re-deployments.
- Exceptions, risk decisions, approvers, and end dates.

Store evidence in an access-controlled, retention-governed incident system. If an artifact or log copy must be retained for investigation, quarantine it, encrypt it, and restrict access; never allow secret-bearing copies to continue being used in builds or deploys.

## 16. Runbook Example: Committed Registry Token

Suppose a token with package registry write permissions appeared in a config file and was committed to a repository. The token may have been cloned and forked. A reference response workflow:

1. Open an incident; identify which registry owns the token, owner, write permissions, repository, and the first commit containing the token.
2. Pause publish workflows if they continue using the token; do not wait for history rewriting.
3. Revoke the old token at the registry and create a new token able to write only the needed package namespace, or migrate to OIDC federation.
4. Inspect registry audit logs from the first commit through revocation: uploads, deletions, tag changes, token creation, or permission changes.
5. Replace the config file with a secret manager reference; verify workflows do not print tokens to logs.
6. Rewrite Git history using an approved tool; coordinate force-push and ask internal clones/forks to re-sync.
7. Check mirrors, CI caches, artifacts, backups, and pull request refs; document places unable to be verified or deleted.
8. Run secret scanning across the cleaned repository and confirm the old token is rejected.
9. Run a test publish with the new credential, verify permissions stay within the expected namespace, and save audit evidence.
10. Re-enable workflows once owners and security teams confirm gates.

If audit logs show the token uploaded unfamiliar packages or altered tags, quarantine packages, identify consumers that downloaded them, inspect digests, and assess affected releases. Rewriting Git does not remediate already-published packages.

## 17. Runbook Example: Secret in a Runner Image

Suppose a runner image was built with a credential file to access private dependencies. The image was pushed to an internal registry and used to spin up multiple runners.

1. Identify the image digest and runners created from that digest.
2. Revoke the credential at the dependency system; establish new authentication via federation or a secret manager.
3. Halt provisioning runners from the affected image and mark the old image unusable.
4. Inspect the Dockerfile, build context, layers, history, and caches to pinpoint where the secret entered.
5. Inspect registries, mirrors, snapshots, and active runners; isolate or destroy runners per evidence procedures.
6. Build a new image from clean source without credentials; if build-time secrets are needed, use temporary secret mounts.
7. Scan the new image and all layers; check configs, labels, environment, history, and build metadata.
8. Publish the new image by digest, update runner pools, and verify new runners contain no secrets.
9. Clean up old images per retention and registry policies; identify remaining blobs or snapshots.
10. Inspect audit logs of systems the old credential could access and document findings.

Never merely delete the file from the current image. Old layers can still be pulled if old images or digests remain in the registry. Old credentials must be revoked before old image cleanup finishes.

## 18. Verification of Completion and Incident Closure Criteria

Do not close an incident just because a file disappeared from one location. Verify both credential invalidation and known copies. Use this checklist:

- [ ] Old credential is revoked, disabled, rotated, or rejected by policy.
- [ ] Replacement credential is issued with least-privilege scope and has an owner.
- [ ] Pipelines no longer use the old secret; new jobs authenticate via approved mechanisms.
- [ ] Affected artifacts, images, Git refs, and logs are quarantined, cleaned, or access-restricted per policy.
- [ ] Forks, clones, mirrors, caches, backups, and downloads are evaluated; unresolvable limitations are documented.
- [ ] Target system audit logs are inspected across the exposure window.
- [ ] New artifacts are built from verified sources, scanned for secrets, and bound to new digests/provenance.
- [ ] Deployments reference the right new artifacts and have passed required approvals.
- [ ] No signs remain of the old credential continuing to be used post-revocation.
- [ ] Root cause and preventive actions have owners and deadlines.

Some immutable backups may retain old data until retention expires. When immediate deletion is impossible, confirm the credential is invalidated, restrict backup access, and record expiration dates. Closure criteria must distinguish "credential invalidated" from "all physical copies gone"; these two states are not always reached simultaneously.

## 19. Preventing Recurrence

After an incident, determine why the secret entered storage and why existing controls failed to detect or block it. Do not merely remind the committer; fix workflows and designs so similar mistakes are harder to make.

Often-useful improvements:

- Migrate long-lived credentials to OIDC/workload identity or secret managers.
- Reduce credential scopes, lifetimes, and permissions; separate tokens by repository, environment, and task.
- Enable secret scanning at pre-commit, pull request, repository history, image, and artifact stages.
- Use `.gitignore` and `.dockerignore` as supporting layers while inspecting actual build contexts and packaged files.
- Use BuildKit secret mounts or equivalent mechanisms; never use Docker `ARG`/`ENV` to pass secrets.
- Build credential-free runner images and recreate runners per job.
- Package artifacts via allowlists, scanning layers and metadata before publishing.
- Block revoked artifacts or images from deployment steps using digests and policies.
- Monitor access to secret managers, registries, KMS/HSM, and cloud IAM.
- Rehearse revocation and cleanup runbooks to measure response times.

Measure time from detection to credential revocation, time to identify copies, percentage of repositories/images/artifacts scanned, count of remaining long-lived credentials, and rate of overdue exceptions. Use metrics for improvement, not to replace assessing the scope and risk level of each incident.

## 20. Implementation Principles

When a secret is exposed, handle the credential before cleaning Git, images, artifacts, caches, or logs. Identify the secret type, permissions, target systems, and owner; revoke or rotate; prevent pipelines from continuing to spread it; then check for signs of abuse and inventory all copies. Afterward, clean each system, rebuild artifacts from clean sources, and verify the old credential is no longer accepted.

Deleting a file does not invalidate a credential; rewriting history does not erase forks, clones, or backups; deleting a tag does not necessarily erase layers; deleting an artifact from a registry does not erase downloaded or deployed copies. Close an incident only when the old credential's permissions are invalidated, known copies are addressed or remaining limits documented, pipelines have recovered with new identities, and preventive actions have accountable owners.
