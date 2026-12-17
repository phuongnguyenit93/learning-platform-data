# Replacing Suspected Compromised Runners Instead of Just Cleaning the Workspace

A CI/CD runner is a code-execution machine and typically holds access to repositories, registries, secret managers, cloud APIs, or internal networks. If a runner shows signs of compromise, merely deleting the workspace or restarting the agent does not restore trust. Malicious code may have altered binaries, services, scheduled tasks, network settings, credential stores, image caches, or operating system startup components. It may also have copied tokens externally before the workspace was cleaned.

Within **DEVSECOPS_PIPELINE_SECURITY**, a runner suspected of compromise must be treated as an untrusted asset. Prevent it from accepting new jobs, isolate it from sensitive systems, preserve evidence needed for investigation, revoke at-risk identities and credentials, and replace it with a fresh machine built from a verified image and configuration. Workspace cleanup is routine data hygiene; it does not prove the runner's kernel, agent, host, or trust state is clean.

## 1. Why Deleting the Workspace Is Not Enough

The workspace is usually only a small slice of a runner's state. A job can affect:

- Runner agent binaries, services, or updaters.
- Users, groups, file permissions, PATH, and machine-level environment variables.
- Scheduled tasks, cron jobs, startup items, or background services.
- Container runtimes, image layers, volumes, build daemons, and caches.
- SSH agents, Git credential helpers, cloud CLI caches, certificate stores, and token files.
- Firewall rules, routes, proxies, DNS, tunnels, or network configurations.
- Kernel modules, drivers, system libraries, and OS components.
- Machine metadata, identity agents, or credential-issuance mechanisms.

Malicious code can persist outside the checkout directory. It can wait for the next run, alter files the agent will execute, intercept or tamper with logs, or use the machine's identity to keep accessing services. If only the workspace is deleted, modifications outside the workspace remain.

Furthermore, a credential that was read may have been copied elsewhere. Deleting a file on the runner does not erase copies on other machines or invalidate the token. To stop further use, credentials must be revoked or rotated at the issuing/receiving systems, and active sessions must be inspected.

## 2. When Should a Runner Be Replaced?

Not every job failure proves a runner is compromised. However, when indicators suggest host integrity or machine identity was affected, prioritize quarantine and reprovisioning over attempting in-place cleaning.

Indicators requiring evaluation:

- Runner agent, binaries, or images do not match approved versions/hashes.
- Unmanaged services, users, scheduled tasks, background processes, or startup entries appear.
- Abnormal access occurs to secret managers, cloud metadata, registries, or internal networks.
- Job credentials are used from unrelated IPs, devices, runners, or timestamps.
- The host exhibits out-of-process changes to configs, permissions, firewalls, proxies, or certificates.
- Caches, volumes, or workspaces contain unexplained content.
- Untrusted code ran on a runner shared with high-privilege workloads.
- The runner exhibits persistence, unauthorized command execution, or telemetry evasion attempts.
- Changes that occurred on the machine cannot be fully determined.

Replacement decisions must rest on remaining trust. If host integrity cannot be proven, continuing to build or deploy on that machine creates unnecessary risk. In particular, runners with access to production, signing services, or sensitive secrets require a low threshold for replacement.

## 3. Quarantine Immediately Upon Suspicion

The first objective is stopping the runner from executing further jobs and cutting off its access paths. Quarantine must be triggered from the control plane or independent management infrastructure, never relying on cleanup scripts running on the suspect host.

Initial actions:

1. Disable the runner or set it offline in the CI provider; block intake of new jobs.
2. Isolate networking at the infrastructure layer, keeping only an approved investigative channel if needed.
3. Block runner access to secret managers, writable registries, cloud control planes, and production environments.
4. Revoke or invalidate at-risk runner registration credentials and machine identities.
5. Pause job scheduling for the associated runner group or pool if blast radius cannot yet be scoped.
6. Record quarantine timestamp, operator, runner ID, instance ID, and policy changes.

Do not rush to reboot or delete the machine if incident responders need to preserve evidence. If the runner is actively causing harm, prioritize containment per the runbook; decisions to power off, preserve state, or snapshot must follow incident response procedures and lead investigator guidance.

~~~mermaid
flowchart TD
    A["Detect anomalous indicator"] --> B["Disable runner and block new jobs"]
    B --> C["Isolate network / resource access"]
    C --> D["Preserve evidence per IR policy"]
    D --> E["Revoke at-risk identities and credentials"]
    E --> F["Investigate blast radius"]
    F --> G["Provision new runner from trusted image"]
    G --> H["Verify hardening and new identity"]
    H --> I["Re-admit per trust tier"]
~~~

## 4. Preserving Evidence Before Destroying the Machine

Replacing a runner does not mean skipping investigation. Preserve enough evidence to establish origin, timeline, actions, and impact scope. Collect evidence from independent systems before deleting instances, disks, or volumes.

Evidence sources can include:

- CI provider: run ID, attempt, job ID, workflow revision, runner ID, actor, and timestamps.
- Identity provider: token exchanges, principal, issuer, subject, audience, role, and sessions.
- Cloud audits: API calls, resources, request IDs, source IPs, and outcomes.
- Registries: package/image pushes, digests, tags, principals, and timestamps.
- Network telemetry: DNS, proxies, firewalls, flow logs, and anomalous connections.
- Runner infrastructure: instance metadata, image ID, boot logs, agent version, processes, and configuration changes.
- Artifacts/caches: digests, provenance, build origin, write permissions, and downstream consumers.

If host state must be retained for analysis, follow approved forensic procedures. Snapshots or disk images must be encrypted, access-controlled, recorded with collector and checksum, and protected against tampering. Never re-attach a suspect disk to a production runner or use it as a source for provisioning new machines.

Do not place absolute trust in logs stored on the suspect runner itself; malicious processes may have altered or deleted local logs. Cross-check local data with audit logs from the CI provider, identity provider, cloud, registries, and network control plane. Keep run references and timestamps to correlate sources.

## 5. Revoking Associated Identities and Credentials

Runners often hold multiple identity layers. When a host may have been controlled, evaluate every credential the runner or jobs on it could have read or requested.

| Identity/credential | Action to consider |
|---|---|
| Runner registration token/credential | Disable runner record, revoke credential, and mint fresh registration credentials per procedure |
| Machine identity/certificate | Revoke or disable old certificate/identity; check trust bindings and control plane permissions |
| OIDC trust subject | Block the runner/job workload subject or federation condition if signs of abuse appear |
| Exchanged credentials | Revoke issued sessions or credentials; reduce role privileges if supported by provider |
| Git token/PAT | Revoke tokens potentially read; inspect repository audits and write access |
| Registry credential | Disable old keys/tokens; inspect pushed packages/images or altered tags |
| Cloud key/service principal | Disable keys, revoke sessions, and audit resources within the role's scope |
| SSH key/agent | Revoke at-risk keys or certificates; inspect authorized keys and agent forwarding |
| Signing permission | Block signing requests; investigate signatures and artifacts generated during the suspect window |

Do not merely remove credentials from environment variables or local files. A malicious process may have copied tokens. Revocation must occur at the issuer or receiving service. For self-contained JWTs, blocking new tokens may not invalidate already-issued ones; inspect TTLs, denylists/introspection, and exchanged credentials. If a cloud role issued sessions outliving the OIDC token, revoking cloud sessions or reducing permissions is a separate step.

If a runner shared credentials with other runners, do not assume every consumer was compromised. However, evaluate rotating shared credentials and migrating valid consumers to newly scoped credentials so the old runner can no longer use them.

## 6. Determining the Blast Radius

Investigation scope is not limited to the last job run on the machine. Examine the entire period from the last verified clean state until quarantine and credential invalidation.

Investigative questions:

- Which runs/jobs did the runner execute, and from which repositories, branches, and workflow revisions?
- Which jobs ran code from pull requests, dependencies, or unvetted artifacts?
- Which secrets could the runner read, which OIDC tokens did it request, and which resources did it access?
- Which credentials could have been read, and what are their lifetimes/roles?
- Did any token exchanges, API calls, or sessions appear outside job execution times?
- Were any packages, images, releases, signing requests, or deployments produced from the runner?
- Were caches, artifacts, or volumes written by the runner consumed by other jobs?
- Did other runners share the same image, credentials, cache namespaces, or control plane?

Build a timeline with run IDs, attempts, job IDs, runner IDs, source SHAs, workflow SHAs, principals, resources, and artifact digests. Whenever an artifact cannot be proven built on a clean builder, quarantine the artifact and rebuild from verified source/revisions on a fresh runner.

## 7. Replacing with a Fresh Runner from Trusted Sources

Replacement runners must be built fresh from images and configurations with clear provenance. Never clone state from the suspect machine, restore old workspaces, or reuse unverified disks/caches.

Reprovisioning workflow:

1. Select an approved, updated base image with a defined digest/version.
2. Verify image provenance, signatures, or release origin per organizational policy.
3. Create a new instance/VM/microVM in the subnet and runner group matching the trust tier.
4. Apply the hardening baseline: unprivileged user, firewall, logging, endpoint protection, and runtime configuration.
5. Install the runner agent from a verified source; pin version and verify integrity.
6. Issue a new machine identity and short-lived registration credential.
7. Assign the runner to the exact repository/project/group; never grant broad permissions just to restore service quickly.
8. Configure dedicated workspace, cache, artifact, and network policies.
9. Run health checks and test jobs without sensitive secrets.
10. Verify telemetry, audit logs, cleanup, and runner destruction work properly before taking sensitive workloads.

If the standard image or provisioning pipeline could have been affected by the same attack vector, verify the control plane, image builder, templates, and IaC as well. A fresh machine built from a tampered image is not a clean runner.

## 8. Never Reuse State from a Suspect Runner

During replacement, evaluate these components independently:

- **Workspace:** do not copy source/build outputs from the old machine to the new one without verification; re-checkout from an explicit commit SHA.
- **Caches:** quarantine caches written by the old runner; rebuild caches from verified dependencies.
- **Artifacts:** inspect digests, provenance, and builder identity; rebuild if origin cannot be proven.
- **Container images/layers:** do not reuse layers built by the old runner in trusted release flows.
- **Volumes/disks:** do not re-attach old volumes; if needed for forensics, keep isolated in an investigative zone.
- **Runner configuration:** rebuild from reviewed IaC or baselines rather than copying configs directly off the host.
- **Credentials:** issue fresh identities; never reuse tokens or certificates from the old runner.
- **Logs:** pull from centralized systems; do not treat copying local logs alone as complete.

Old artifacts may be retained for investigation or archival per policy, but must be labeled unverified and excluded from release pipelines until inspection criteria are met.

## 9. Verifying the New Runner Before Pool Admission

Do not let a new runner accept production workloads immediately upon agent registration. Run independent verification:

| Domain | Check | Evidence |
|---|---|---|
| Image | Image ID/digest matches approved version | Image provenance, version, and checksum |
| Agent | Binary and version match trusted source | Hash/package signature and agent health |
| Identity | Fresh machine identity and runner registration | Principal ID, scope, and audit events |
| Permissions | No unneeded write or admin privileges | Policy/role review and negative access tests |
| Network | Reaches only required endpoints | Egress policy, firewall, and flow logs |
| Workspace | Created fresh, contains no old run data | Workspace ID and cleanup test |
| Cache | Dedicated namespace, does not restore untrusted caches | Cache key/policy and cache origin |
| Logging | Logs ship outside the runner | CI, host, and network telemetry |
| Lifecycle | Cleanup/runner destruction operates properly | Job completion, cleanup outcome, and instance termination |
| Artifacts | Test build has valid digest/provenance | Verified attestation or build metadata |

Test both allowed and denied behaviors. For example, a source-read-only runner must be denied when trying to write to a repository; a test runner must fail to obtain production credentials; a new runner must be pulled from the pool if cleanup or telemetry fails.

## 10. Restoring Service by Trust Tier

Do not bring the entire runner pool back online all at once. Restore in phases:

1. Provision a new runner for low-sensitivity tasks holding no secrets or write privileges.
2. Verify logging, cleanup, networking, and identity.
3. Add reviewed build workloads, still separated from publish/deploy.
4. Grant registry or signing rights to dedicated runners/jobs only after security gates pass.
5. Permit production deployments once artifacts, provenance, and approvals are verified.
6. Monitor for anomalies and keep the old runner quarantined until the investigation concludes.

If runner pools span multiple trust tiers, never place a fresh runner into a high-privilege pool solely because it shares the same image. Runner groups, networking, credentials, and policies must remain segregated by workload type.

## 11. Example Quarantine and Reprovisioning Flow

The example below is a high-level workflow, not commands for a specific CI provider:

~~~text
1. Disable runner-id in the CI control plane.
2. Tag instance-id as quarantined and stop the scheduler from assigning jobs.
3. Isolate networking per incident-response policy.
4. Gather run/job references and logs from independent systems.
5. Revoke runner identity, registration credentials, and at-risk workload credentials.
6. Verify the image digest and IaC template used to build the replacement runner.
7. Provision a fresh instance with a fresh identity and minimal runner group.
8. Run health checks, negative permission tests, and cleanup tests.
9. Admit workloads by trust tier after owner confirmation.
10. Destroy the old runner once evidence is preserved and the incident process permits.
~~~

The order among evidence preservation, power-off, and privilege revocation may shift depending on whether active exploitation is underway. Organizational runbooks must specify decision authorities and emergency coordination channels. The goal is stopping ongoing damage without destroying investigative evidence.

## 12. Common Mistakes

**Simply deleting the workspace and putting the runner back online.** Persistence can sit outside the workspace; the host has not been proven clean.

**Restarting the agent or rebooting the machine.** Rebooting does not remove installed malicious services, tasks, binaries, or configurations.

**Deleting token files without revoking credentials.** Stolen copies remain usable.

**Cloning from a snapshot of the suspect machine.** Snapshots can preserve persistence or unauthorized changes.

**Reusing old caches/artifacts.** Subsequent jobs may execute content generated by the compromised runner.

**Reusing runner registration credentials.** The old machine or anyone holding the old credential can re-register or spoof the configured runner.

**Overlooking the image builder and control plane.** New runners can be re-infected if the image source or IaC was altered.

**Placing new runners straight into production pools.** Identity, permissions, networking, cleanup, and logging must be checked first.

## 13. Suspect Runner Replacement Checklist

- [ ] Runner is disabled and accepts no new jobs.
- [ ] Network/resource access is isolated per incident policy.
- [ ] Required evidence is collected from independent sources and preserved properly.
- [ ] Run IDs, job IDs, runner ID, image, source/workflow revisions, and related artifacts are recorded.
- [ ] Old runner registration credentials and machine identities are invalidated.
- [ ] Credentials/tokens/sessions potentially read by jobs are assessed and revoked/rotated.
- [ ] Cloud, registry, repository, signing, and deployment audit logs have been reviewed.
- [ ] Caches, volumes, image layers, and artifacts written by the old runner are quarantined or verified.
- [ ] New runners are created from verified images, IaC, and agents; no old state cloned.
- [ ] New runners have dedicated identities, workspaces, caches, and network policies.
- [ ] Permission tests, health checks, logging, and cleanup tests all pass.
- [ ] Workloads restore by trust tier; the old runner is destroyed only when the investigation permits.
- [ ] Root cause, containment time, handled credentials, and recovery evidence are documented.

## Conclusion

A runner suspected of compromise cannot be trusted again merely by wiping the workspace or restarting the agent. Disable and quarantine it from the control plane, preserve evidence, revoke at-risk identities and credentials, determine the blast radius, and provision a replacement machine from verified images/IaC. Workspaces, caches, volumes, artifacts, runner identities, and logs each have separate lifecycles; never reuse state from a suspect host in trusted release flows. New runners should enter the pool only after checks on images, agents, permissions, networking, telemetry, cleanup, and artifact provenance pass.
