# Publicly exposed secret

A publicly exposed secret is a situation where sensitive credentials or authentication material are placed in a location accessible to unauthorized parties. A secret can be an API key, access key, password, token, private key, certificate private key, database credential, signing key, webhook secret, cloud credential, or connection string containing authentication information. Exposure locations can include public repositories, packages or container images, configuration files, logs, tickets, paste sites, shared documents, build artifacts, public buckets, websites, client applications, or commit history.

An exposed secret must be assumed to have potentially been copied. Deleting the line containing the secret from the current page does not invalidate the credential; copies may remain in Git history, forks, caches, logs, artifacts, backups, search indexes, or third-party systems. If the secret still grants access, an attacker can use it to access data, call APIs, create workloads, modify configurations, release software, or pivot to other systems.

Handling requires combining containment, evidence preservation, scoping, credential revocation or rotation, locating all copies, assessing actions that occurred, and post-remediation verification. The goal is to invalidate old credentials, limit the impact of exposure, restore a trusted state, and prevent secrets from reappearing in development or operational workflows.

This lesson covers identifying public exposure, classifying secrets, assessing blast radius, coordinating incident response, safely revoking/rotating, handling Git and artifacts, reviewing logs and cloud environments, verifying remediation, and building preventive controls.

## Learning objectives

After this lesson, learners can:

- Identify types of secrets and locations where they can become publicly exposed.
- Distinguish between secret exposure, credential misuse, and credential compromise.
- Assess severity based on credential type, permissions, exposure duration, and reachability.
- Perform containment and evidence preservation following incident response procedures.
- Identify the owner, issuer, scope, audience, expiry, and systems using the secret.
- Plan revocation or rotation to minimize the window in which old credentials remain valid.
- Locate secret copies in Git history, artifacts, images, logs, caches, and third-party systems.
- Investigate signs of unauthorized usage and expand scope when necessary.
- Verify new credentials, workloads, and policies after remediation.
- Design secret management, scanning, least privilege, and prevention guardrails.

## 1. What is a publicly exposed secret?

A secret is authentication data or confidential material that a holder can use to prove identity, sign data, decrypt information, or obtain access permissions. A publicly exposed secret occurs when that value appears where unauthorized parties can retrieve it, directly or via copies.

Examples:

- Cloud access key committed to a public repository.
- API token appearing in a JavaScript bundle or mobile application.
- Database password written to logs or configuration files with public read permissions.
- Private SSH key attached to an issue or shared document.
- Signing key residing inside an unprotected build artifact.
- Webhook secret published in integration documentation.
- OAuth client secret appearing in a source map.
- Kubernetes secret or environment dump stored in public storage.
- Backup containing credentials shared with improper permissions.
- Password or recovery code sent over an inappropriate channel.

A secret does not need a familiar prefix or format to be dangerous. A connection URL, JSON blob, certificate bundle, or high-entropy string can contain authentication information.

## 2. Distinguishing exposure, misuse, and compromise

These three states are related but not synonymous.

| State | Meaning | Action |
|---|---|---|
| Exposed | Secret appears in a location accessible to unauthorized parties. | Contain exposure, determine scope, and assess likelihood of copying. |
| Misused | Evidence exists that the secret was used outside its intended purpose or by an invalid actor. | Incident response, revoke, investigate activity and impact. |
| Compromised | Grounds indicate the secret or control was obtained by an unauthorized party. | Handle as credential compromise, revoke/rotate, and check for persistence. |
| Suspected | Insufficient evidence to conclude, but exposure conditions may have occurred. | Maintain investigation state, preserve evidence, and prioritize appropriate containment. |

A public secret in a repository may not yet show signs of unauthorized use, but must still be treated as exposed until very limited access and exposure duration are proven per policy. Do not wait for anomalous behavior in logs before starting revocation of a high-privilege credential.

## 3. Common types of secrets

| Type | Examples | Impact if exposed |
|---|---|---|
| Cloud credential | Access key, service principal secret | Access resources, create workloads, modify IAM. |
| API key | SaaS, payment, messaging, maps API | Call APIs, consume quota, or access data. |
| User password | Admin, database, service account | Log in or access systems. |
| OAuth token | Access token, refresh token | Perform actions according to scope and audience. |
| Private key | SSH, TLS, signing key | Authenticate, decrypt, or sign data. |
| Database credential | Username/password, connection string | Read, modify, or delete data. |
| Webhook secret | Shared signing secret | Spoof or falsely verify events. |
| Encryption key | Data encryption key, KMS material | Decrypt data or undermine data protection. |
| Recovery material | Recovery code, backup credential | Bypass account recovery flows. |
| Machine identity | Client certificate, workload token | Impersonate a service or workload. |

Classification must consider both function and effective permissions. A metadata-read-only API key may carry lower impact than a firmware release signing key. An expired credential may still require investigation if the token could have been exchanged for another long-lived credential.

## 4. Locations where secrets can become public

Secrets can appear across many layers of the development and operational lifecycle.

- Source repository, branches, tags, forks, and Git history.
- Pull requests, issues, code reviews, discussions, and release notes.
- CI/CD logs, build outputs, test reports, and pipeline variable dumps.
- Container images, image layers, packages, binaries, and source maps.
- Public buckets, object storage, backups, snapshots, and exports.
- Websites, frontend bundles, mobile applications, and static assets.
- Application logs, debug traces, crash dumps, and telemetry.
- Ticketing systems, chat, email, and shared documents.
- Paste sites, forums, public gists, and search indexes.
- Vendor portals, support attachments, and SaaS integrations.
- Environment files, shell history, notebooks, and temporary files.
- Monitoring dashboards, alert payloads, and notification channels.
- Terraform state, deployment manifests, and configuration archives.
- Kubernetes manifests, secret exports, and diagnostic bundles.

Reviews must trace the secret through copies and downstream systems. Deleting from the original source is only one part of remediation.

## 5. Why do secrets get exposed?

Causes usually relate to storage, sharing, build, and operational processes.

- Credentials hardcoded in source code or configuration.
- Developer accidentally committing an environment file.
- Secrets logged when debug mode is enabled.
- CI/CD printing environment variables or command lines.
- Build artifacts containing configuration files or source maps.
- Public buckets or repositories with misconfigured access permissions.
- Credentials shared over chat, email, or tickets.
- Secrets reused between development and production.
- A single key having overly broad scope or excessively long lifetime.
- Secrets not rotated after personnel or vendors depart.
- Secret scanners not running on branches, forks, or artifacts.
- Incident procedures failing to identify all copies.
- Secrets included in uncontrolled backups or snapshots.
- Mobile/web clients embedding credentials that cannot remain secret client-side.

Root cause review must examine why the secret was created, stored, used, and shared that way. Simply deleting a commit without fixing the pipeline or secret management will cause the issue to recur.

## 6. Severity classification

Prioritize handling based on permissions and potential impact, not solely on where it was found.

Factors:

- Secret type and issuing system.
- Scope, role, permissions, and audience.
- Whether it grants production, admin, control plane, or sensitive data access.
- Whether the secret is still active or expired/revoked.
- Public exposure duration and reachability of the exposed location.
- Whether forks, mirrors, caches, downloads, or clones exist.
- Whether the credential is reused in other systems.
- Whether audit logs and telemetry exist for investigation.
- Whether there is evidence of misuse, token issuance, or data access.
- Whether it can be revoked immediately or workloads must transition first.
- Whether the secret can sign or decrypt long-lived data.

Reference matrix:

| Level | Example | Handling direction |
|---|---|---|
| Critical | Root/admin cloud key, production signing key, private key accessing critical systems | Emergency incident response, revoke/rotate, and blast radius assessment. |
| High | Production database credential, token reading sensitive data, vendor remote access | Early containment, verify usage, and coordinated rotation. |
| Medium | Scoped API key or staging credential with network boundary | Revoke/rotate, check reuse and related environments. |
| Low | Expired test credential with no remaining permissions and verified evidence | Record, verify status, and remove copies. |
| Unknown | Unknown owner, permissions, or validity | Keep in investigation status, identify issuer, and prioritize clarification. |

If scope or status cannot be determined, do not unilaterally downgrade risk. Clearly document uncertainties and evidence collection actions.

## 7. Initial containment

When a public secret is detected, reduce continued access and limit new copies.

Initial steps:

1. Record the URL, repository, artifact, or exposure location and detection timestamp.
2. Identify secret type, issuer, and owner if possible without spreading the value.
3. Restrict access at the public source per procedure.
4. Preserve minimum necessary evidence before making changes.
5. Notify incident/security owners per internal process.
6. Determine whether the credential is still valid and its permissions.
7. Plan revocation/rotation matching the urgency level.
8. Locate known copies and prevent further sharing.
9. Monitor authentication logs and anomalous activity.
10. Record the timeline and accountable owners.

Do not copy the full secret value into incident tickets, chat, or reports. Use a secret ID, approved fingerprint, issuer name, or reference to a controlled evidence store.

## 8. Preserving evidence before cleanup

Deleting public content can destroy partial evidence of location, timing, and exposure scope. However, do not delay critical containment solely to over-collect data.

Evidence needs to balance preservation and containment:

- URL or resource ID of the exposure location.
- Repository, commit hash, branch, tag, and push timestamp.
- Artifact digest, image digest, or package version.
- Detection timestamp and public access duration if known.
- Permission/access settings at the time of verification.
- Secret identifier or issuer metadata, without the plaintext value.
- Credential creation, rotation, expiry, and revocation history.
- Authentication logs, API audit, and resource access logs.
- CI/CD run ID, pipeline version, and job metadata.
- Copies found and related systems.
- Hash of collected evidence if required by procedure.

Maintain copies according to proper chain of custody and retention. Redact secrets before sharing with teams that do not require access. Explicitly note which sources lack logs or where initial exposure time cannot be determined.

## 9. Identifying issuer, owner, and credential scope

Before rotating, accurately determine which system owns the secret and where it is used.

Information to gather:

- Secret ID, key ID, certificate serial, or token reference.
- Issuer, identity provider, or cloud account.
- Owner team and service/application.
- Scope, role, policy, and permission boundary.
- Audience, subject, tenant, and allowed resources.
- Expiry, last-used timestamp, and rotation policy.
- Workloads, jobs, pipelines, or vendor integrations using it.
- Environment and region.
- Secret manager reference and version.
- Whether the credential is reused or inherited from a template.

Do not determine ownership solely from an environment variable name or string prefix. Cross-check issuer metadata, secret manager, deployment manifests, and audit logs.

If a secret is used by multiple services, build a consumer list before rotating unless immediate revocation is needed to stop active abuse. Document unverified dependencies so workloads are not missed.

## 10. Revoking and rotating credentials

Revoking invalidates the old credential. Rotating generates a new credential and transitions legitimate workloads to the new value. Depending on the secret type, the two operations may occur in different orders.

### 10.1. When immediate revocation is needed

Prioritize immediate revocation under emergency procedures when:

- Evidence shows the credential is actively being abused.
- The secret holds admin privileges or sensitive data access.
- A production private key or signing key is public.
- The credential can create additional identities or issue tokens.
- Exposure cannot be quickly and safely restricted.
- Incident policy requires immediate revocation.

After revocation, check affected legitimate workloads and transition them to new credentials via a secure workflow.

### 10.2. When coordinated rotation is needed

For service credentials serving live systems, a plan may include:

1. Create a new credential with minimal scope.
2. Store it in an approved secret manager.
3. Update workloads and pipelines in sequence.
4. Verify services use the new credential.
5. Revoke the old credential at the approved time.
6. Check all replicas, workers, and scheduled jobs.
7. Monitor authentication failures and retries.
8. Confirm the old credential is no longer valid.

Do not keep two broadly privileged credentials active longer than necessary. If active abuse is occurring, containment and revocation may take priority over continuity; coordinate with the incident commander and service owner to manage any outage.

## 11. Rotation sequence by secret type

| Secret | Primary action | Verification points |
|---|---|---|
| Cloud access key | Disable/revoke old key, create new key or workload identity | All accounts, roles, regions, and workload consumers. |
| API key | Revoke or regenerate at issuer | Scope, quota, allowed origins/IPs, and downstream clients. |
| Database password | Change credential, update secret store and connection pools | Replicas, batch jobs, backup tools, and connection strings. |
| OAuth refresh token | Revoke token/grant or session at issuer | Token family, consent grants, and app integrations. |
| SSH private key | Remove corresponding public key from authorized trust, issue new key | Bastions, servers, automation, and known_hosts context. |
| TLS private key | Reissue certificate/key pair and replace at endpoints | Chain, SAN, mTLS clients, pinning, and edge/origin. |
| Signing key | Rotate per key management procedure | Trust stores, verifiers, release pipelines, and artifact signatures. |
| Webhook secret | Create new secret and update sender/receiver | Signature verification, retry queues, and event replay. |
| Encryption key | Follow key management/crypto-shredding procedure | Data decryption capability, wrapped keys, and backups. |

For encryption or signing keys, do not make arbitrary changes. Assess impact on encrypted data, issued signatures, client trust, and ability to verify historical artifacts.

## 12. Finding copies in Git and source control

Secrets can persist in old commits even after deletion from current files.

Review:

- Commit history and deleted files.
- Branches, tags, releases, and pull requests.
- Forks, mirrors, and internal clones.
- Public gists, issues, discussions, and patches.
- CI checkout caches and source archives.
- Git bundles, backups, and developer clones per procedure.
- Generated documentation and source maps.

Save commit hashes, repository IDs, and paths for traceability. Use secret scanning or approved tools to search for fingerprints without printing secret values to terminals or logs.

History rewriting can reduce the chance others find the secret in the current repository, but it does not revoke an exposed credential. Forks and clones may retain old copies. Perform history rewrites according to source control procedures, coordinating with owners and notifying repository users to avoid losing legitimate work.

## 13. Finding copies in artifacts, images, and packages

Build artifacts can retain secrets even after source code is fixed.

Inspect:

- Container image layers and metadata.
- Package archives, wheels, jars, zips, and installers.
- Binaries, bundles, source maps, and static assets.
- Build outputs, test reports, and generated configs.
- Release attachments and artifact registries.
- Mobile application packages and embedded resources.
- VM images, machine images, snapshots, and templates.
- Build caches and mirror registries.
- SBOM or provenance metadata if containing sensitive information.

If an artifact is public or deployed, identify its digest, download locations, and consuming workloads. Rebuild the artifact from clean source after removing the secret, release a new version, and block redeployment of the old digest.

Do not merely delete tags or rename packages. Old artifacts may still be accessible by digest or direct URL. Revoke download permissions, quarantine, or purge per policy and retention rules.

## 14. Finding copies in logs, tickets, and communication channels

Secrets frequently leak through diagnostic output or convenient sharing.

Sources to check:

- Application logs and debug traces.
- CI/CD job logs and test outputs.
- Shell history, notebooks, and terminal captures per procedure.
- APM, tracing, error reporting, and crash dumps.
- Alert payloads and notification channels.
- Issue trackers, code reviews, and support tickets.
- Chat, email, and file attachments.
- Shared documents, spreadsheets, and knowledge bases.
- Customer support bundles and vendor portals.
- Monitoring dashboards and exported reports.

Determine retention, access permissions, exports, and deletion/redaction capabilities per policy. Some logs must be kept for investigation; in that case, restrict access, redact per procedure, and record evidence rather than deleting arbitrarily.

Do not ask employees to resend the secret as proof. Use secret references, metadata, and redacted logs.

## 15. Checking cloud, storage, and backups

Secrets may reside in unmanaged cloud resources or publicly shared storage.

Review:

- Public buckets/objects and access policies.
- Snapshots, disk images, and backup archives.
- Terraform state and deployment state.
- Environment variable dumps and function configurations.
- Instance metadata or diagnostic exports.
- Secret manager replication and version history.
- KMS key policies, grants, and wrapped keys.
- Cloud audit logs and resource access logs.
- Cross-account sharing and external principals.
- CDN caches, static websites, and signed URLs.

If a secret is in backups or snapshots, determine whether copies can be deleted per retention or must be kept as evidence. Credential revocation remains the core action to invalidate access; deleting a file from one bucket does not replace revocation.

## 16. Checking frontend, mobile, and client-side secrets

Any value distributed to a browser or user device can be observed by users or software on the device. Never embed server-side secrets in client bundles.

Review:

- JavaScript bundles and source maps.
- Mobile app packages and resources.
- Local storage, IndexedDB, and browser caches.
- URL queries, fragments, and redirects.
- Client configurations and feature flags.
- Whether embedded public API keys have restrictions.
- Analytics events, crash reports, and telemetry.
- Browser extensions or plugins.
- Documentation and sample applications.

Certain public identifiers or client keys are designed to appear client-side but must have appropriate restrictions, quotas, and monitoring. Distinguish controlled public keys from credentials with data access or privileged action rights.

If a client needs backend access, use appropriate flows such as user authentication, short-lived tokens, restricted audience/scope, and server-side authorization. Do not rely on obfuscation or encoding to protect secrets.

## 17. Investigating unauthorized usage

After identifying the secret, check whether the credential was used during the exposure window.

Look for:

- Authentication from unusual IPs, ASNs, regions, or devices.
- Out-of-baseline or off-hours API calls.
- Token issuance, role assumptions, and permission changes.
- New resources, new keys, new users, or new policies.
- Data reads, exports, downloads, or deletions.
- Secret access from unrelated workloads.
- Failed/successful logins and MFA events.
- Unusual CI/CD deployments, builds, or releases.
- DNS, network egress, and cloud control plane activity.
- Changes to webhooks, OAuth consents, or callbacks.

Correlate timestamps of secret exposure, credential issuance, log retention, and revocation. Do not conclude there was no usage solely because logs are absent; systems may not log completely or logs may have expired.

If misuse evidence exists, expand the incident scope to related resources, identities, and data paths. Check for persistence and credentials created using the original secret.

## 18. Assessing blast radius

A secret can grant access to more resources than the system where it was discovered.

Map out:

- Issuer and corresponding principal.
- Permissions, roles, scopes, and policy attachments.
- Accounts, subscriptions, projects, and tenants.
- Accessible APIs, databases, buckets, and services.
- Further tokens or credentials that can be issued.
- Trust relationships and role assumptions.
- Consuming workloads, pipelines, and vendors.
- Data that can be read, modified, exported, or deleted.
- Other secrets accessible from the initial resources.
- Related backups, replicas, and recovery systems.

Build the blast radius map based on effective permissions, not just role names. A role with policy conditions or permission boundaries may differ from permissions shown in a single policy file.

Prioritize containment by highest achievable privilege and greatest impact. Clearly mark unverified areas.

## 19. Secret rotation in distributed systems

A secret may be cached or used by multiple replicas and asynchronous tasks.

Check:

- Replicas, pods, VMs, and serverless instances.
- Background workers, cron jobs, and scheduled pipelines.
- Connection pools and long-lived sessions.
- Sidecars, init containers, and service meshes.
- Queue messages or retry payloads.
- Regional deployments and disaster recovery.
- Local caches and secret refresh intervals.
- CI/CD environments and deployment agents.
- Vendor integrations and external clients.

After rotation, verify every consumer has received the new credential. Tokens issued prior to revocation may have independent lifetimes; check session/token revocation capabilities at the issuer.

If the old credential continues to be used after rotation, identify missed consumers or un-updated secret sources. Do not extend the old credential indefinitely for compatibility.

## 20. Handling signing keys and certificate private keys

Signing keys can impact long-term trust of software, packages, firmware, documents, or tokens. Certificate private keys can allow endpoint impersonation or decryption of certain traffic depending on configuration.

Actions needed:

- Identify key ID, algorithm, usage, and trust chain.
- Inspect systems and artifacts signed during the exposure window.
- Identify certificate serial, SAN, issuer, and relying parties.
- Revoke the certificate or replace the key per CA/KMS/HSM procedures.
- Issue new keys/certificates and update trust stores.
- Review artifacts signed with the old key and acceptance policies.
- Check pinning, mTLS, certificate renewal, and backups.
- Preserve evidence of key versions and revocation timestamps.
- Assess potential software tampering or spoofing.
- Coordinate with downstream consumers and vendors when necessary.

Do not delete key material or certificate records before determining investigation needs and historical artifact verification requirements. Rotating a signing key may require a trust transition process and notifying consuming systems.

## 21. Cleaning the exposure source and copies

After containment and revocation/rotation, remove the secret from unauthorized locations per procedure.

Actions may include:

- Remove the secret from current files and replace with a secret reference.
- Rewrite Git history when approved and with a coordinated plan.
- Rebuild clean artifacts and images.
- Quarantine or purge public artifacts per retention policy.
- Redact logs, tickets, or attachments per policy.
- Revoke sharing links and fix access permissions.
- Purge old caches or static assets where possible.
- Request vendors delete copies and provide confirmation if contractually required.
- Check backups and snapshots against retention/legal hold.
- Update documentation and sample code.

Cleanup order must preserve evidence and avoid disrupting investigation. Do not delete originals that may serve as evidence before the incident owner confirms. Do not treat cleaning copies as a substitute for credential revocation.

## 22. Prevention via secret manager

Secrets should be stored in a dedicated management system with access control, auditing, versioning, and rotation policies.

Controls:

- Approved centralized secret manager or vault.
- Workload identity instead of static credentials whenever possible.
- Least privilege per service, action, and resource.
- Short-lived tokens and restricted audiences.
- Automatic rotation for supported credential types.
- Controlled versioning and rollback.
- Audit logs for read, write, rotate, and revoke operations.
- Periodic access reviews.
- Separation between production and non-production.
- Never place secrets in source code or images.
- Avoid passing secrets via command line or logs when safer methods exist.
- Restrict secret retrieval from developer workstations.
- Alert when secrets are read by unusual workloads or principals.

A secret manager does not automatically solve all risks. If a workload can read the entire vault, compromising that workload can still expose many secrets. Partition vaults, paths, roles, and policies along service boundaries.

## 23. Secret scanning and prevention in the SDLC

Secret scanning should be deployed at multiple points in the source and artifact lifecycle.

Control layers:

- Pre-commit or local scanners.
- Pull request and branch protection.
- Repository full-history scans.
- CI/CD pipeline scans.
- Container image and package scans.
- Artifact registry scans.
- IaC/configuration scans.
- Public exposure monitoring within authorized scope.
- Runtime log scanning with redaction.
- Secret manager auditing and anomaly detection.

When a scanner detects a secret:

1. Do not print the full value into output.
2. Identify type, issuer, and confidence.
3. Create a finding with a safe reference.
4. Assign an owner and SLA based on risk.
5. Revoke/rotate if a real credential was exposed.
6. Clean source and artifacts.
7. Add regression tests or rules if needed.
8. Close the finding after verification.

Allowlists must include justification, scope, and a review date. Never allowlist an entire file or repository merely because a scanner produced a false positive.

## 24. Incident response workflow for a publicly exposed secret

~~~mermaid
flowchart TD
    A[Detect exposed secret] --> B[Preserve minimum evidence]
    B --> C[Identify issuer, owner and scope]
    C --> D{Active or high privilege?}
    D -->|Yes| E[Contain and revoke urgently]
    D -->|No| F[Plan controlled rotation]
    E --> G[Map consumers and blast radius]
    F --> G
    G --> H[Rotate and update workloads]
    H --> I[Search copies and investigate misuse]
    I --> J[Clean source, artifacts and logs]
    J --> K[Retest old credential and new workloads]
    K --> L[Update finding and prevention controls]
~~~

Detailed workflow:

1. Detect: identify exposure location and secret type.
2. Preserve: record minimum evidence and protect originals.
3. Identify: determine issuer, owner, permissions, and consumers.
4. Contain: restrict public access and revoke credential based on urgency.
5. Rotate: issue new credential and transition legitimate workloads.
6. Investigate: review usage, data access, and persistence.
7. Eradicate copies: clean Git, artifacts, logs, and sharing systems.
8. Verify: confirm old credential is rejected and new workloads operate properly.
9. Recover: restore functionality and monitor for errors.
10. Learn: update policies, scanning, and ownership.

If signs indicate credential abuse, coordinate with the incident commander and expand the investigation workflow. Do not limit the incident to the file containing the secret.

## 25. Post-remediation testing

Retesting must prove both that the old credential is no longer valid and that the new secret is used properly.

Verify:

- Old credential is revoked/disabled at the issuer.
- Authentication or API requests using the old credential are rejected.
- Related tokens/sessions are revoked per issuer capability.
- All legitimate workloads use the new credential.
- Replicas, workers, pipelines, and regions are updated.
- Scope of the new credential is properly restricted.
- Secret no longer appears in current source, released artifacts, or reviewed logs.
- Git history/forks/caches have been handled per plan.
- Audit logs show no remaining anomalous activity.
- Application health and business workflows function properly.
- Detection rules properly catch test secret exposure cases.
- Evidence is redacted and linked to the finding.

Do not record old or new secret values in test reports. Use secret ID/version, issuer response, authentication result, and log references.

## 26. Outcomes and closure

| Outcome | Meaning | Action |
|---|---|---|
| Contained | Public source has been restricted, but the credential is not yet proven invalid. | Continue revoking/rotating and checking copies. |
| Revoked | Old credential is no longer accepted by the issuer. | Verify tokens/sessions and consumers. |
| Rotated | New credential issued and workloads transitioned. | Verify coverage and new scope. |
| Partially remediated | Some consumers or copies remain unhandled. | Keep finding open and track residual exposure. |
| Inconclusive | Unable to verify validity or scope. | Collect evidence and keep investigation open. |
| Closed | Old credential invalidated, legitimate consumers working, and sufficient evidence exists. | Close per approval policy and monitor for recurrence. |
| Reopened | Old credential still valid or secret reappears. | Reopen incident/finding and assess blast radius. |

Do not close a finding simply because the secret was deleted from a public page. Closure must rely on revocation effectiveness, consumer transition, critical copies handled, and investigation findings.

## 27. Practical scenario: cloud access key in a public repository

A public repository contains a configuration file with a cloud access key. A scanner detects a commit from three weeks ago. The repository has now deleted the file, but the key remains active and belongs to a principal with permissions to read storage and create instances.

### Analysis

- Identify issuer, key ID, principal, and active policies.
- Inspect the repository, commits, forks, pull requests, and clone mirrors.
- Determine public visibility and the window during which the file could be downloaded.
- Check authentication, API audits, storage access, and resource creation during the exposure window.
- Identify whether legitimate workloads use this key.
- Search for the key in pipelines, environments, images, and backups.

### Handling

1. Preserve the commit hash and redacted evidence.
2. Revoke the key per incident procedure.
3. Check derived tokens/sessions or credentials.
4. Create a new workload identity or credential with minimal scope.
5. Transition legitimate workloads and verify all consumers.
6. Review principal activity during the exposed period.
7. Clean Git history per procedure and notify repository owners.
8. Scan related artifacts, forks, and repositories.
9. Add secret scanning to pull requests and full-history scans.
10. Retest that the old key is rejected and new workloads operate properly.

If audit logs show the principal created instances or read data outside baseline, expand the incident scope to the affected resources and data.

## 28. Practical scenario: private key in a container image

A private key is discovered inside a layer of a container image pushed to a public registry. The image tag was deleted from the visible listing, but the image digest remains accessible via its known URL. Several production workloads are also running this image.

Required actions:

- Identify image digest, tag, layers, and push timestamp.
- Identify private key type, issuer, certificate, and using endpoints.
- Inspect registry access logs, image pulls, and workload inventory.
- Revoke/reissue certificate or key per the trust model.
- Build a new image from clean source and verify it contains no key.
- Deploy the new image to all replicas, regions, and workers.
- Quarantine/purge the old image per retention and evidence policies.
- Check backups, caches, and registry mirrors.
- Verify client trust, pinning, and mTLS after rotation.
- Monitor authentication attempts using the old certificate.

Do not equate tag deletion with image deletion. Digests and mirrors can retain old artifacts.

## 29. Checklist for handling a publicly exposed secret

### Detection and triage

- [ ] Exposure location, timestamp, and source are recorded.
- [ ] Secret is classified by issuer, type, and permissions.
- [ ] Owner, consumers, scope, and expiry are identified.
- [ ] Public visibility, exposure duration, and copies are assessed.
- [ ] Evidence is preserved without spreading the secret value.

### Containment and rotation

- [ ] Incident/security owner is notified per procedure.
- [ ] Old credential is revoked or has an approved rotation plan.
- [ ] Related tokens/sessions are reviewed.
- [ ] New credential has minimal scope and is stored in secret manager.
- [ ] All workloads, replicas, workers, and pipelines have transitioned.
- [ ] Unauthorized usage is investigated.

### Cleanup and verification

- [ ] Git history, forks, artifacts, and images are reviewed.
- [ ] Logs, tickets, chat, backups, and vendor copies are assessed.
- [ ] Old credential is rejected upon retest.
- [ ] Legitimate workloads function with the new credential.
- [ ] Secret no longer exists in released artifacts or source.
- [ ] Evidence is redacted and linked to the finding.
- [ ] Secret scanning, rotation, and ownership controls are improved.

## 30. Common mistakes

**Only deleting the secret from the current file.** Git history, forks, and artifacts may still retain copies. Revoke the credential and find all places it propagated.

**Waiting for evidence of misuse before revoking.** Public credentials may already be copied. Evaluate permissions and exposure duration for timely containment.

**Rotating while forgetting consumers.** Workers or other regions may continue using the old key. Verify dependencies and complete rollout.

**Creating a new credential with equally broad permissions.** Incidents can repeat. Grant minimal scope and appropriate lifetimes.

**Pasting the secret into tickets for convenience.** Tickets and notifications can widen exposure. Use safe references and redacted evidence.

**Deleting logs before preserving evidence.** Loses visibility into usage and blast radius. Coordinate preservation and redaction per policy.

**Only deleting an image tag.** Digests or mirrors may still be downloadable. Identify artifact identity and handle copies.

**Treating frontend secrets as safe because they are obfuscated.** Users can inspect client assets. Use restricted public keys or server-side authentication flows.

**Not checking issued tokens/sessions.** Revoking a key may not automatically invalidate all sessions. Verify issuer revocation mechanics.

**Not addressing root causes.** Secrets continue to be committed or logged. Add secret managers, scanning, and guardrails to the SDLC.

## 31. Completion criteria

A publicly exposed secret incident should only be considered handled when it can be proven that:

- The secret and exposure location are identified with evidence.
- Issuer, owner, scope, audience, and consumers are verified.
- The old credential is revoked or invalidated per issuer mechanism.
- Derived tokens/sessions or credentials are assessed.
- Legitimate workloads transitioned to a new credential with least privilege.
- In-scope replicas, pipelines, workers, and regions are updated.
- Unauthorized usage and blast radius are investigated.
- Git, artifacts, images, logs, backups, and third-party copies are reviewed.
- The secret no longer exists in released source/artifacts.
- Retesting proves the old credential is rejected and new workloads operate properly.
- Evidence is preserved, redacted, and linked to the finding.
- Secret scanning, ownership, rotation, and prevention guardrails are improved.
- Residual risks and unverified items have owners, deadlines, and handling plans.

If invalidation of the old credential is not yet verified or unmigrated consumers remain, keep the finding open. Deleting the secret string from where it was found is insufficient to prove risk has been eliminated.

## Key terms to remember

- **Secret:** authentication data or confidential material used to verify identity, sign, decrypt, or grant permissions.
- **Public exposure:** a secret accessible to unauthorized parties.
- **Credential compromise:** a credential or control obtained by an unauthorized party.
- **Issuer:** the system that issues or manages credentials.
- **Scope:** the set of actions or resources a credential is permitted to access.
- **Audience:** the system or service for which a token is issued.
- **Revoke:** invalidate a credential or token.
- **Rotate:** replace a current credential with a new one.
- **Blast radius:** the scope of systems, data, and permissions potentially impacted.
- **Secret manager:** a system for storing, distributing, and managing secret lifecycles.
- **Git history:** commit and change history of a repository.
- **Artifact:** a build output such as a package, binary, image, or release archive.
- **Workload identity:** an identity issued to an application or workload.
- **Least privilege:** granting only the minimum permissions necessary.
- **Evidence preservation:** safeguarding evidence for investigation and auditing.
- **Residual exposure:** copies or access paths remaining after containment.
