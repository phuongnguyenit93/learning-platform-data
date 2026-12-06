# Handling Secret Exposure Incidents and Controlled Access Recovery

## 1. When a Secret Is Exposed, Handle Both the Credential and Access Paths

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, an **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy along standardized paths (*golden paths*). The service catalog tracks owners and dependencies; software templates standardize services; the self-service API provisions secret bindings, certificates, workload identities, and platform infrastructure. These capabilities accelerate provisioning, yet when a credential leaks, the organization must know which service owns it, who can use it, which consumers depend on it, and how to replace it safely.

A **secret exposure incident** occurs when passwords, API tokens, private keys, certificate bundles, session credentials, connection strings, or other authentication data are accessed, distributed, or used outside authorized boundaries. Values can leak via Git, CI/CD logs, container images, workflow history, tickets, chat, developer machines, backups, or observability systems. A credential may be copied without triggering obvious anomalous traffic.

Incident response must achieve four goals:

1. **Containment:** stop the credential from continuing to authenticate or spread further.
2. **Scope and evidence:** determine affected data, principals, services, consumers, and activity while preserving required evidence.
3. **Recovery:** issue new credentials/identities inside a trusted boundary and restore services in controlled order.
4. **Prevention:** handle residual copies, close leak paths, and add controls and tests to prevent recurrence.

Simply deleting a secret line from a file does not close an incident. Simply rotating a credential is also insufficient if plaintext remains in logs, images, backups, or tickets. Conversely, purging every record immediately can destroy evidence or violate retention obligations. Incident response must coordinate **credential containment, data containment, service recovery, and evidence preservation**.

### Learning Objectives

After this lesson, learners can:

1. Detect and classify exposure incidents for passwords, tokens, private keys, certificates, and identities.
2. Assess severity, blast radius, and likelihood of credential misuse.
3. Trigger incident processes, assigning an incident commander and technical owners.
4. Choose among disabling, revoking, rotating, or replacing per provider semantics.
5. Preserve evidence without re-distributing secrets.
6. Restore workloads, sessions, connections, and access under least privilege.
7. Verify old credentials fail and services operate on new identities.
8. Handle logs, Git history, artifacts, backups, external integrations, and communications.
9. Design runbooks, tabletop exercises, metrics, and post-incident reviews.

## 2. Distinguishing Exposure, Compromise, and Misuse

Not every finding shares the same severity, yet any value appearing outside its intended boundary must be handled systematically.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Exposure** | Credential appears in an unauthorized location or audience | Token in CI logs readable by developers outside the team |
| **Disclosure** | Credential shared with an unauthorized person/system | Private key attached to a vendor support ticket |
| **Compromise** | Evidence or reasonable suspicion that an untrusted party controls the credential/identity | Access key committed to a public repository |
| **Misuse** | Credential used for actions outside intended purpose | API token calling unfamiliar endpoints |
| **Exfiltration** | Data/credentials extracted outside trust boundaries | Secret store dump downloaded |
| **Persistence** | Attacker maintains access after initial credential is handled | Creating extra users, tokens, or keys |
| **Residual copy** | Copy surviving after the primary source is cleaned | Token lingering in Git history or backups |

Exposure does not automatically prove misuse, yet you cannot assume safety simply because no strange requests surfaced. Credentials can be copied and held for later use. Revocation decisions must weigh credential type, permissions, audience, accessibility, and evidence confidence.

### 2.1. Distinguishing Findings from Incidents

A scanner finding might be a false positive or test fixture. Responders must verify data type and location without pasting suspected values into chat, issues, or other logs. Until proven synthetic, keep it under investigation and treat it as a potentially live credential.

### 2.2. Secrets Are Not the Only Sensitive Data

Incidents can involve:

- Passwords, API keys, bearer tokens, and refresh tokens.
- Private keys, signing keys, certificate keystores, and passphrases.
- Database connection strings and signed URLs.
- Session cookies, OAuth authorization codes, and recovery tokens.
- Cloud identity federation tokens and workload metadata.
- Personal data, customer payloads, or business data.
- Internal topology, policy configurations, and privileged resource identifiers.

Risk depends on usability, privilege scope, lifetime, environment, and spread. A log holding customer data may trigger privacy incident workflows even without credentials.

### 2.3. Expired Values Can Still Be Critical Evidence

An expired credential may no longer authenticate, yet still reveals:

- Whether the same secret value was reused elsewhere.
- Whether linked refresh tokens or sessions stay valid.
- Whether the key signed data that remains trusted.
- Whether newer credentials were minted under the same identity/permissions.
- How dissemination paths and audiences exposed the copy.

Never dismiss a finding solely because metadata says `expired`. Check issuer semantics and linked credentials.

## 3. Incident Response Phases

Incident response can be structured into the following phases. In severe incidents, several run in parallel; the coordinator must maintain one unified timeline and decision log.

~~~mermaid
flowchart TD
    A[Detect or report exposure] --> B[Triage and declare incident]
    B --> C[Scope identities, data and consumers]
    C --> D[Contain credential and access paths]
    D --> E[Preserve evidence and investigate activity]
    E --> F[Replace credential and recover service]
    F --> G[Verify old access denied and new access works]
    G --> H[Clean residual copies under retention policy]
    H --> I[Post-incident review and control improvements]
~~~

### 3.1. Detection

Sources include secret scanners, provider alerts, SIEMs, access anomalies, developer reports, vendor notices, audit findings, or linked incidents. Every finding needs timestamp, source, resource scope, and owner.

### 3.2. Triage

Identify credential type, permissions, environment, audience, validity, accessibility, and signs of usage. Decide whether to declare an incident and escalate immediately.

### 3.3. Containment

Stop continued access: revoke/disable credentials, lock principals, terminate sessions, restrict networks, pause pipelines, or block leak channels. Tailor actions to threat and service impact.

### 3.4. Investigation and Evidence

Preserve audit logs, provider events, Git/CI metadata, image digests, access timelines, and decision records. Avoid storing additional plaintext secrets.

### 3.5. Recovery

Issue new credentials/keys, update consumers, restore least-privilege access, and check service health. Never re-enable suspected compromised credentials just for fast recovery.

### 3.6. Eradication and Lessons

Handle copies per policy, eradicate persistence, fix root causes, add tests, and monitor for recurrence.

## 4. Incident Roles and Responsibilities

Incidents need one coordinator and clear owners. Never allow multiple teams to run uncoordinated revokes/rotations simultaneously.

| Role | Responsibilities |
| --- | --- |
| **Incident commander (IC)** | Set severity, priorities, assignments, coordinate decisions, keep timeline |
| **Security incident lead** | Assess compromise, threat activity, evidence, and containment |
| **Service owner** | Assess impact, consumers, recovery sequence, and service validation |
| **Platform/IDP operator** | Coordinate secret manager, identity, workflows, runtime, and catalog |
| **Credential/provider owner** | Execute revoke/rotate where access is authenticated |
| **SRE/on-call** | Monitor availability, traffic, rollouts, and recovery |
| **Data/privacy owner** | Assess personal/customer data and notification obligations |
| **Legal/compliance** | Guide preservation, retention, and external reporting per policy |
| **Communications lead** | Standardize updates for internal staff, customers, or partners |

One person may wear multiple hats in smaller incidents, yet approvals and privileged actions must still be logged. Developers spotting exposures should know how to report fast rather than trying to investigate the entire blast radius solo.

### 4.1. Incident Commander Maintains a Decision Log

Record:

- Detection and declaration timestamps.
- Finding/incident ID and severity.
- Credential reference, service/environment, and owner.
- Disable/revoke/rotate decisions and rationale.
- Executing person and provider operation reference.
- Service impact, exceptions, and risk acceptance.
- Verification evidence and closure timestamp.

Never log plaintext secrets, private keys, raw tokens, or full connection strings.

### 4.2. Bounded Break-Glass

Incidents may require emergency authority to revoke tokens, disable principals, or swap keys. Break-glass requires principal, scope, reason/incident ID, expiration, audits, and post-incident review. Never let break-glass become a way to skip approvals for routine work.

## 5. Triage: Assessing Severity and Scope

Fast, structured triage avoids two mistakes: waiting too long to contain, or revoking broadly and causing unnecessary outages.

### 5.1. First Questions

1. What data leaked: password, token, private key, certificate bundle, or personal data?
2. Is the credential still valid or able to refresh/derive others?
3. Does it belong to production, staging, development, or which tenant?
4. What privileges does the principal hold: read, write, admin, sign, decrypt, or deploy?
5. Who can reach the exposure location: public, entire org, one team, or a vendor?
6. Could the record have been pulled, cloned, exported, forwarded, or cached?
7. Are there signs of anomalous authentication or actions?
8. Do shared consumers or other services use the same credential?
9. Does the provider support instant disable/revoke, or do delays/session caches apply?
10. Are privacy, legal hold, or external notification duties triggered?

### 5.2. Reference Severity Matrix

| Level | Indicators | Response Direction |
| --- | --- | --- |
| **Critical** | Privileged production key / private signing key public or misused; CA/root/tenant admin compromise | Declare incident immediately, urgent containment, security/leadership escalation |
| **High** | Production credential with write/admin rights or broad audience exposed outside team | Urgent revoke/rotate per provider semantics; inspect activity and consumers |
| **Medium** | Narrow-scope or staging credential exposed to unauthorized internal audience, no misuse seen | Verify rapidly, rotate on tight deadline, check related environments |
| **Low / confirmed test data** | Non-authenticating marker/test fixture holding zero real data | Document, verify origin, close finding per process |

Real severity weighs impact, exploitability, exposure duration, privileges, environment, and confidence. Even a read-only token can be critical if it accesses sensitive data.

### 5.3. Separating Credential Scope from Data Scope

One credential can access many resources; one resource can be accessed by many credentials. Investigate both directions:

- Credential → principal → permissions → resources/data.
- Resource/data → principals → credentials → consumers.

Do not merely search where the secret string appeared; map the permissions and data it unlocks.

### 5.4. Establishing the Exposure Window

Capture milestones:

- Credential creation/issuance.
- First appearance in an unauthorized location.
- Public/share/clone/export time if known.
- Detection time.
- Disable/revoke time.
- Time old access was rejected.
- Time consumers completed recovery.

When exact timestamps are unknown, record estimated ranges and evidence sources; never state guesses as facts.

## 6. Identifying Exposure Sources and Copies

Credentials escape trust boundaries along many paths. Finding the source stops ongoing leaks, clarifies audience, and tells you where copies live.

### 6.1. Git Repositories and Source Control

Inspect:

- Commits, branches, tags, pull requests, and code reviews.
- Forks, mirrors, clones, and local checkouts.
- CI checkout caches and build workspaces.
- Package/source archives and release bundles.
- Git hosting audits, access logs, and webhooks.

Deleting the secret line from `HEAD` leaves it in commit history, forks, clones, and archives. Revoke credentials first; clean repositories afterward per source control and retention procedures. Never treat force-pushing as credential revocation.

### 6.2. CI/CD and Build Systems

Locations to check:

- Console logs and step outputs.
- Environment dumps, shell xtrace, and command arguments.
- Artifacts, test reports, and debug bundles.
- Runner workspaces, caches, and temp files.
- Reusable workflows, pipeline templates, and deployment summaries.
- Organization/project/environment variables.
- Runner registration tokens, deploy tokens, and OIDC federation.

A job may write secrets to logs before masking runs or build unscanned artifacts. Identify jobs, runners, audiences, and copies.

### 6.3. Container Images and Package Artifacts

Check:

- Image layers and build contexts.
- Docker build args and environments.
- Package files, source maps, and debug symbols.
- Registry mirrors, pull-through caches, and deployment caches.
- Release archives, SBOM attachments, and support bundles.

Deleting tags does not necessarily purge image blobs or mirrors. If a secret resides in a layer, assess every image sharing that layer; revoke the credential regardless of image deletion.

### 6.4. Logs, Traces, Metrics, and Workflow History

Check:

- Application logs, access logs, and exception outputs.
- OpenTelemetry span attributes, events, and baggage.
- Metric labels and exemplars.
- Workflow step outputs, retry queues, dead-letter queues, and task history.
- APM/SIEM exports, dashboards, saved queries, and alerts.
- Email/chat/ticket integrations.

Identify downstream sinks and vendor recipients. UI redaction does not prove backend history is clean.

### 6.5. Chat, Email, Tickets, and Support Channels

Credentials get pasted into:

- Chat messages, threads, channel exports.
- Email bodies, attachments, and forwards.
- Ticket descriptions/comments/attachments.
- Screen recordings, screenshots, and meeting notes.
- Vendor support portals and file uploads.

Lock down audiences and handle copies per each platform's policies. Never re-quote suspected values inside incident reports.

### 6.6. Developer Workstations and Devices

Check:

- Shell history, terminal scrollback, and clipboards.
- Local configs, dotfiles, IDE settings, and debug outputs.
- Browser storage, downloads folders, and password managers.
- Local container images, volumes, and build caches.
- Laptop backups, sync folders, and removable media.

Never ask developers to send secret-bearing files over chat to investigate. Use secure collection guidance or approved endpoint management tools.

### 6.7. Backups, Snapshots, and Archives

Identify:

- Git, CI, log store, and secret manager backups.
- Database snapshots/exports.
- Volume/image snapshots.
- Object storage versioning.
- Archives, DR copies, and vendor retention.

Backups may be immutable or prohibit single-record deletion. Restrict access, revoke credentials, and record retention expiration dates instead of claiming full deletion without verification.

### 6.8. Exposure Map

An exposure map tracks containment:

| Source | Audience | Copies / Downstream | Containment Action | Owner |
| --- | --- | --- | --- | --- |
| Git repository | Repo collaborators | Forks, clones, PR refs | Revoke credential; clean history per policy | Repo owner |
| CI logs | Project members | APM/exports/artifacts | Restrict logs; purge/redact where allowed | CI owner |
| Container registry | Registry readers | Mirrors, caches, deployed images | Revoke; replace image and restrict pull | Platform |
| Chat/ticket | Channel/assignees | Exports, notifications | Restrict/delete where permitted | Workspace owner |
| Backup/archive | Backup operators | DR copies | Access restriction and retention plan | Data owner |

## 7. Containment: Stopping Further Credential Use

Containment picks actions matched to credential semantics. Removing a secret from its leak location lowers future copying yet leaves already-downloaded copies usable.

### 7.1. Decision Order

1. Can the credential be revoked/disabled immediately without breaking shared consumers?
2. If not, can new principals or credentials be split out quickly for legitimate consumers?
3. Must already-issued sessions/grants/tokens be disabled?
4. Can networks/roles/policies be restricted while preparing replacements?
5. Does the provider have delays, caches, or active sessions to handle?
6. Who holds authority to accept service disruption?

If attackers could use a key/credential, prioritize containment per the incident commander. Never stretch overlap just for zero downtime when doing so preserves unauthorized access.

### 7.2. Disable, Revoke, Rotate, or Replace?

| Action | When Used | Notes |
| --- | --- | --- |
| **Disable** | Temporarily lock principal/key/account or usage path | Reversible, yet check provider semantics |
| **Revoke** | Invalidate credential/token/certificate | May leave existing sessions open |
| **Rotate** | Swap value to new version and migrate consumers | Needs inventory, verification, and retirement |
| **Replace** | Move to a new principal/identity/key | Usually needs permission and consumer updates |
| **Restrict** | Narrow scope/network/role while investigating | Does not replace revoke if already copied |
| **Terminate sessions** | Drop active sessions/tokens/connections | Depends on provider and runtime |

### 7.3. Containment by Credential Type

**Database passwords**

- Disable login or change password per provider semantics.
- Terminate active sessions if misuse risk exists.
- Check for shared database users before revoking.
- Create dedicated new logins for legitimate consumers.
- Inspect connection pools and audits.

**API keys / cloud access keys**

- Disable key ID or principal.
- Strip role/policy grants if needed.
- Revoke derived sessions/tokens.
- Monitor provider audits past cutoff.
- Mint new least-privilege keys/identities.

**OAuth client secrets**

- Disable client credential or client if needed.
- Revoke refresh grants/sessions/tokens per semantics.
- Check access token TTLs and resource server caches.
- Mint new client credentials or switch to workload identity.

**Private signing keys**

- Block crypto operations or disable keys in KMS/HSM.
- Stop producers signing with affected keys.
- Assess previously signed tokens/artifacts.
- Generate new keypairs and update verifiers per incident policy.

**TLS/mTLS certificates**

- Revoke leaf certificate if needed.
- Block identity registration/trust mapping.
- Replace keypairs and certificates.
- Check peer revocation semantics, sessions, and open connections.

**Workload identities**

- Disable principals/registrations/trust conditions.
- Block issuing new tokens/SVIDs.
- Revoke sessions or narrow scopes.
- Verify peers stop accepting the old identity.

### 7.4. Containment Must Not Create Fresh Leaks

- Never paste credentials into commands, tickets, or chat.
- Never print provider responses to inspect them.
- Never export private keys to "save evidence."
- Never send debug bundles holding environments or headers.
- Use credential references, key IDs, serials, and operation IDs.
- Use approved secure channels for privileged steps.

### 7.5. When Credentials Are Shared

If multiple services share a credential:

1. Identify consumers and owners.
2. Assess whether dedicated credentials can be split out quickly.
3. For severe compromises, the incident commander decides revoking the shared credential and accepting impact.
4. Until revoked, restrict scope/network, block risk sources, and set a short deadline.
5. Issue replacements for legitimate consumers.
6. Confirm old credentials are rejected.

Never let "shared" become an excuse to keep a compromised credential alive indefinitely.

## 8. Investigating Activity and Preserving Evidence

Investigation determines whether the credential was used, what actions happened, and what data may have been accessed. Collect sufficient evidence without copying secret values.

### 8.1. Evidence Sources

- Secret manager access audits and version history.
- Cloud IAM/API audits and key usage.
- Database authentication/connection logs.
- OAuth issuer, token issuance, grant/revocation events.
- KMS/HSM signing/decrypt operations.
- Certificate issuance/revocation records.
- Git hosting access, clone, fork, and download metadata.
- CI job, runner, artifact, and deployment events.
- Container registry pulls and image digests.
- Network, gateway, DNS, and service mesh logs.
- EDR/endpoint telemetry per authorized procedure.

### 8.2. Investigation Questions

- Who accessed the exposure location and when?
- Was the credential downloaded, cloned, or exported?
- Were there successful authentications outside expected patterns?
- Were IAM policies altered, or new users/tokens/keys/trusts created?
- Was data read, exported, deleted, or modified?
- Are persistence mechanisms or secondary credentials present?
- Do other services/environments share the credential?
- Do provider logs have gaps, lag, or retention limits?

### 8.3. Preserving Evidence

- Record source, timestamp, timezone, and collector.
- Store immutable events/exports per incident policy.
- Generate checksums or chain-of-custody metadata if needed.
- Restrict who can access evidence.
- Log all collection steps and transformations.
- Separate raw evidence from broadly shared summaries.
- Never edit raw logs to hide findings.

### 8.4. Keep Matched Secrets Out of Evidence Packages

Evidence typically needs only:

- Finding ID and detector/source.
- File/object reference and location.
- Credential type and provider/account.
- Safe fingerprints if policy permits—never arbitrary password hashes.
- Principal, permissions, and exposure timeline.
- Provider actions/references and audit events.

If forensic samples must be held, use a dedicated encrypted/access-controlled evidence vault with formal approval—never ordinary incident tickets.

### 8.5. Distinguishing "No Logs" from "No Access"

Seeing zero requests does not prove a credential went unused. Possible reasons:

- Auditing was disabled or missed events.
- Provider logs lagged or sampled.
- Attackers haven't used the credential yet.
- Credentials were used via previously issued sessions/tokens.
- Source attribution was incomplete.
- Log retention expired.

Incident reports must state evidence coverage and limitations clearly.

## 9. Recovering Services with Clean Credentials and Identities

Post-containment, restore service along a clean trust path. Never reuse suspected compromised credentials or restore secrets from backups without verifying provenance.

### 9.1. Recovery Principles

- Mint fresh credentials/keys inside trusted boundaries.
- Grant least privilege per service/environment.
- Authenticate workload identities before distribution.
- Use controlled secret managers, KMS/HSMs, or runtime agents.
- Update consumers by cohort.
- Verify new requests/connections and provider-side identities.
- Keep old credentials revoked; never re-enable them to end an outage.
- Synchronize catalog, inventory, audits, and owners.

### 9.2. Questions a Recovery Plan Must Answer

1. Which services must recover first and why?
2. Which provider issues the new credentials?
3. Which principals/permissions are allowed to use them?
4. Which consumers need updates, restarts, or reloads?
5. Are there dependencies on shared resources or partners?
6. What evidence proves the service uses the new credential?
7. Must any data or sessions be reconciled?
8. What gates allow restoring traffic?

### 9.3. Do Not Reopen Traffic Merely Because Health Returns 200

Health endpoints may skip sensitive dependencies. Before restoring traffic, check:

- Authentication to databases/APIs/providers using the new credential.
- Authorization matching service/tenant/resource.
- Readiness across all replicas.
- Queues/workers processing messages cleanly.
- Error rates, latency, and retry backlogs.
- Networking, TLS/mTLS, and trust chains.
- Zero old credentials lingering in runtime configs.

### 9.4. Cohort Recovery

~~~mermaid
flowchart TD
    A[Issue replacement credential] --> B[Validate credential and permissions]
    B --> C[Update one canary consumer]
    C --> D[Verify new authentication]
    D --> E{Health and policy pass?}
    E -- No --> F[Stop rollout and investigate]
    E -- Yes --> G[Update next cohort]
    G --> H[Verify all consumers]
    H --> I[Restore traffic gradually]
    I --> J[Monitor and close recovery]
~~~

Canaries must exercise the real authentication path. Never run a probe under a separate admin credential to claim application credentials work.

## 10. Recovery by Credential Type

### 10.1. Databases

- Create new logins or passwords per database semantics.
- Grant least-privilege roles; avoid copying admin rights.
- Update secret bindings and runtimes.
- Open new connections; check database/schema and required queries.
- Drain old pools and terminate affected sessions if needed.
- Verify replication, migration jobs, batch runs, and DR.
- Confirm old credentials are rejected.

If the old DB user was shared, separate principals for affected services and surviving consumers before making broad changes.

### 10.2. API Keys and Cloud Access

- Create new narrowly scoped keys/principals.
- Update workloads, CI jobs, and external connectors.
- Verify provider audits show the new key ID/principal.
- Check resource policies and role assignments.
- Disable old keys and revoke sessions.
- Run safe negative authentication tests.

Where providers support workload identity federation, consider replacing static access keys during recovery.

### 10.3. OAuth Clients and Sessions

- Create new client credentials or client registrations.
- Update client instances and fetch new tokens.
- Handle old refresh grants, sessions, and access tokens per provider semantics.
- Check audiences, issuers, scopes, and resource server validation.
- Confirm old client credentials cannot mint tokens.
- Verify how long already-issued tokens remain valid.

### 10.4. Certificates and Workload Identities

- Generate new keypairs from clean agents/KMS/HSMs or runtime boundaries.
- Issue certificates matching SAN/profile/issuer.
- Update trust/identity mappings on peers.
- Reload certificates on ingress/proxies/workloads.
- Verify fresh handshakes and app authorization.
- Revoke old certificates and verify peer revocation semantics.
- Never rotate shared CAs/roots solely because one service's leaf certificate leaked.

### 10.5. Signing Keys

- Create new key versions and protect operations inside KMS/HSM.
- Update verifiers with new public keys per incident plan.
- Stop producers signing with old keys.
- Assess tokens/artifacts signed during the exposure window.
- Revoke/reject potentially forged items per policy.
- Retain public key metadata needed for legitimate forensics/validation.

### 10.6. Encryption Keys

- Map dependent ciphertexts/data keys/wrapped keys.
- If keys were compromised, assess data exposure and re-encrypt/rewrap.
- Never destroy old keys before retained readable data has migrated.
- Restrict decrypt permissions during recovery.
- Check backups, archives, and DR.

## 11. Handling Residual Copies and Downstream Systems

After revoking credentials, copies can still remain. Handle each location balancing security, evidence, retention, and platform capabilities.

### 11.1. Git History

- Revoke credentials before rewriting history.
- Identify affected repositories, branches, tags, PRs, forks, mirrors, and clones.
- Clean history per source-control procedures when warranted.
- Notify users needing to fetch/reclone or clean local copies.
- Inspect package/release/source archives.
- Retain audit metadata and incident references.

History rewrites cannot wipe external clones or exports that already left the system. Never substitute them for revocation.

### 11.2. CI/CD Logs and Artifacts

- Restrict access immediately if needed.
- Map job runs, logs, artifacts, caches, and runner workspaces.
- Redact/purge per capability and retention policies.
- Inspect downstream APM/SIEM exports.
- Rebuild images/artifacts if secrets entered layers.
- Revoke runner/deploy tokens if exposed.

Never wipe all CI logs blindly if needed as evidence or audits; separate restricted evidence from routine log views.

### 11.3. Container Registries and Deployments

- Identify image digests/layers carrying secrets.
- Stop distributing/pulling affected images.
- Rebuild from clean sources.
- Update deployments/manifests and registry references.
- Check mirrors, caches, node image caches, and running containers.
- Revoke credentials regardless of whether images are deleted.

### 11.4. Logs, Traces, Metrics, and Workflow History

- Map log stores, trace backends, event stores, and task histories.
- Restrict query/export/retention access.
- Redact or purge per policies and capabilities.
- Check alerts, dashboards, saved searches, and notifications.
- Handle backups/archives/vendor copies per retention.
- Add producer-side filters/allowlists before persistence.

### 11.5. Email, Chat, Tickets, and Vendors

- Identify recipients, channels, attachments, and forwards.
- Request copy cleanup via proper platform procedures.
- Restrict access and stop further sharing.
- If vendors received credentials, coordinate contractual deletion/revocation confirmations.
- Never include new plaintext in cleanup requests.

### 11.6. Backups and Immutable Storage

When copies cannot be edited or deleted:

- Document locations, owners, and retention expirations.
- Restrict who can restore/read backups.
- Ensure credentials are revoked at providers.
- Enforce restore procedures preventing reactivation of old secrets.
- Retain required encryption keys per data retention while locking down decrypt permissions.
- Record exceptions and risk acceptances.

### 11.7. Local Workstations

Guide developers to clean/refresh local copies via managed channels; check shell history, IDE configs, local containers, and clipboard/sync folders per policy. If device compromise is suspected, escalate to endpoint incident response rather than asking users to delete a file and calling it clean.

## 12. Checking for Persistence and Secondary Credentials

Attackers can use an exposed credential to establish new access. After revoking the initial secret, hunt for persistence changes.

### 12.1. Indicators to Check

- Newly created IAM users, roles, policies, or access keys.
- New OAuth app registrations, grants, refresh tokens, or federation trusts.
- Unusual SSH `authorized_keys` and deploy keys.
- Unusual database users, role grants, triggers, or scheduled jobs.
- KMS/HSM key versions, grants, and signing calls.
- Anomalous certificate issuances/SANs or workload registrations.
- Modified webhooks, CI/CD runners, repository apps, or pipelines.
- Newly launched cloud resources, service accounts, snapshots, or export jobs.
- Altered network rules, DNS records, and gateway routes.

### 12.2. Investigation Scope

Inspect across the exposure window plus appropriate margins before and after. If the credential held admin rights, scrutinize actions capable of creating secondary credentials. If scoped to reading one resource, focus on data access/exports and downstream sharing.

### 12.3. Handle Secondary Credentials Explicitly

Never assume revoking an origin credential automatically invalidates:

- Access tokens issued from a client secret.
- Sessions created by an access key.
- Already-open SSH sessions.
- Already-authenticated database connections.
- Newly minted CA certificates/keys.
- KMS grants or already-issued signed artifacts.

Each follows distinct semantics; verify issuers/providers and consumers.

## 13. Controlled Access Recovery

Post-containment, permissions must be re-established for the service to run. Recovery must not blindly restore all previous rights.

### 13.1. Revalidate Identity and Ownership

- Service/environment remains valid with an active owner.
- Workload identities issue from a clean trust source.
- Repositories/pipelines/runners are free of attacker control.
- Runtime images/artifacts are verified.
- Network paths and endpoints match.
- Data/resource owners approve required permissions.

Until a workload is confirmed clean, never deliver fresh credentials into a potentially compromised runtime.

### 13.2. Least-Privilege Re-Granting

- Issue fresh service-dedicated principals/credentials.
- Grant strictly required actions/resources.
- Bound environment, audience, TTL, and network scope.
- Prefer dynamic/short-lived credentials or federation where suitable.
- Separate read/write/admin and deploy/runtime identities.
- Enable auditing and owner metadata.

### 13.3. Recovery Must Not Create Backdoors

Avoid:

- Timeless temporary admin tokens.
- Opening wide firewalls just to bring the service back.
- Disabling mTLS or hostname verification.
- Passing fresh credentials in chat.
- Sharing one service account across multiple consumers.
- Keeping old credentials active because a consumer hasn't updated.

If temporary exceptions are unavoidable, document scope, owner, expiration, approval, and revocation plan.

### 13.4. Pre-Traffic Verification Checklist

- New principal authenticates cleanly.
- Authorization matches resources/actions.
- Old credential is rejected.
- Runtime uses the new version/reference.
- All required replicas/workers/jobs updated.
- Health/readiness and dependency checks pass.
- Error rates/latency within bounds.
- Zero unresolved persistence findings.

## 14. Incident Communications

Clear communication keeps teams aligned without leaking extra data or creating confusion about state.

### 14.1. Initial Internal Notice

Include:

- Incident ID and severity.
- Affected service/environment or system group.
- Coarse credential category.
- Containment actions underway.
- Known and unknown service impacts.
- Incident commander and update channel.
- Instructions never to copy/share credentials.

Never share plaintext secrets, raw tokens, private keys, signed URLs, or unneeded customer data.

### 14.2. Notice to Service Owners / Developers

Answer:

- Which services require action.
- Which credential/binding references are impacted.
- Which consumers need restarts/reloads/redeploys.
- Deadlines and priority.
- How to verify the new version.
- Support owner and correlation/incident ID.

Never send raw logs/stack traces telling developers to hunt for the secret themselves.

### 14.3. Partner / Customer Notifications

External notifications depend on impact, contracts, privacy/security policies, and legal advice. Communications leads partner with legal/compliance to:

- Confirm verified facts.
- Separate verified facts, hypotheses, and unknowns.
- Describe impacts and mitigations taken.
- State required partner actions.
- Avoid disclosing details helpful to attackers.
- Log recipients and send timestamps.

Never guess legal notification duties from a single finding; escalate to authorized owners.

## 15. Runbook: Credential Committed to Git Repository

### 15.1. Scenario

A developer accidentally commits an API token to an internal repository. A pull request opened and CI ran. The repository has multiple collaborators, forks, and mirrors. Scanners flagged the token hours later.

### 15.2. Steps

1. Open an incident/finding recording repo, commit, branch, file path, credential type, and owner.
2. Never copy the token into issues or chat.
3. Identify provider, principal, scope, expiry, and all consumers.
4. Revoke/disable the token at the provider; mint a replacement via secret manager if needed.
5. Inspect provider audits across the exposure window.
6. Map collaborators, forks, mirrors, clones, and CI artifacts holding the commit.
7. Restrict repo/PR access if needed; clean history per procedure post-containment.
8. Update consumers with the new token and verify live requests.
9. Confirm the old token is rejected.
10. Handle local copies/artifacts and document inability to force-clean external clones.
11. Fix pipelines/templates to standardize secret scanning and credential injection.

### 15.3. Required Evidence

- Revoked provider credential ID.
- Token usage audit.
- Consumer list and new versions.
- Negative authentication test.
- Repository cleanup reference and audience assessment.
- Incident owner, timestamps, and exceptions.

### 15.4. Closure Criteria

Old token fails; service uses new token via secure delivery; repository history and copies addressed per policy; zero unexplained activity; owners formally accept documented residual risks.

## 16. Runbook: Private Key Bundled in Container Image

### 16.1. Scenario

An image build copied a keystore holding a private key into a layer. The image shipped to a registry and deployed to staging, possibly mirrored elsewhere.

### 16.2. Steps

1. Map image digest, layer, build job, registry, and running deployments.
2. Identify certificate/key, purpose, issuer, and permissions.
3. Disable/revoke the key/certificate or key operations per incident severity.
4. Check which principals/runners pulled or exported the image.
5. Generate a fresh keypair/certificate inside a clean runtime/KMS/HSM boundary.
6. Build a clean image lacking key material.
7. Update deployments; check endpoints and all replicas.
8. Verify old keys fail and old images are gone from service.
9. Restrict/delete images/mirrors/caches per retention and evidence rules.
10. Fix Dockerfiles/build contexts/scanners to prevent recurrence.

### 16.3. Notes

Deleting an image tag does not guarantee layer removal from registries/mirrors/caches. The private key may have been pulled out already. Handle the key at the issuer/KMS and assess all copies.

## 17. Runbook: Anomalous Activity on Cloud Access Key

### 17.1. Scenario

The cloud provider alerts that a production access key called APIs from an unusual location/network, listing or reading resources outside normal patterns. A CI deploy job uses that key.

### 17.2. Containment

- Declare High/Critical incident based on accessible privileges and data.
- Identify key ID, principal, roles, policies, and resource scope.
- Disable the key or principal per incident decision.
- Revoke assumed-role sessions/tokens if supported.
- Pause potentially compromised pipelines/runners.
- Restrict networks/policies and block re-issuance.

### 17.3. Investigation

- Query provider audits by key ID/principal.
- Check IAM policy edits and new users/roles/access keys.
- Inspect storage, databases, secret managers, and KMS accesses.
- Check exports/downloads, snapshots, and resource mutations.
- Inspect runner logs/artifacts and source repositories.
- Hunt for persistence such as new role trusts, webhooks, or scheduled jobs.

### 17.4. Recovery

- Provision workload identity federation or a narrowly scoped replacement key.
- Update CI pipelines and verify deploy runs.
- Confirm the old key is rejected.
- Rebuild runners if compromise indicators appear.
- Prune unneeded resources/permissions.
- Watch provider audits post-recovery.

## 18. Runbook: Exposed OAuth Client Secret or Refresh Token

### 18.1. Scenario

An OAuth client secret appeared in logs. The client already minted access tokens and refresh tokens across multiple consumers.

### 18.2. Triage

- Identify client ID, secret credential ID, and grant types.
- Check access token TTLs, audiences, and scopes.
- Check refresh token rotation / reuse-detection semantics.
- Identify resource servers and active client consumers.
- Inspect token issuance/refresh logs.

### 18.3. Containment

- Disable/revoke the client secret.
- Revoke client grants/sessions or refresh tokens per provider.
- Disable the client application if warranted.
- Check resource server introspection/caches and token expiries.
- Replace credentials or switch to workload identity.

### 18.4. Recovery and Verification

- Consumers fetch new tokens using new credentials.
- Verify issuers, audiences, scopes, and resource access.
- Confirm old credentials cannot mint new tokens.
- Track how long old access tokens remain valid and whether revocable.
- Monitor token issuances post-cutoff.

Never claim all access is blocked if already-issued access tokens stay accepted by resource servers until expiry without revocation support.

## 19. Runbook: Compromised Certificate or Workload Identity

### 19.1. Scenario

A workload's mTLS private key may have been stolen from a container/host. Peers trust an internal CA and authorize based on workload identity.

### 19.2. Containment

- Record SAN/URI identity, serial, issuer, key reference, and all consumers.
- Stop issuing SVIDs/certificates for the affected registration.
- Revoke leaf certificate or disable key operations per incident plan.
- Remove identity registrations/trust mappings if needed.
- Block peer authorization and close risky sessions/connections.
- Inspect CA/identity provider for anomalous issuances.

### 19.3. Recovery

- Confirm clean workload images/nodes/agents.
- Mint new keypairs from clean agent/KMS/HSM boundaries.
- Issue fresh certificates matching profiles.
- Update peer trust/authorization if required.
- Reload all replicas and verify mTLS handshakes.
- Confirm old certificates are rejected.
- Audit service calls inside the exposure window.

### 19.4. If a CA or Intermediate Is Affected

This goes beyond a single leaf certificate incident. Escalate to PKI/security authorities to assess trust anchors, full certificate chains, and CA rollover / emergency distrust procedures. Never revoke shared roots/intermediates from service-level automation.

## 20. Runbook: Secrets in Logs, Traces, or Workflow History

### 20.1. Scenario

A provider response containing credentials landed in workflow task history and shipped to APM. The UI masks the value, yet backend storage retains plaintext.

### 20.2. Handling

1. Identify events, workflow operations, providers, sinks, and downstream exports.
2. Revoke/rotate credentials if out-of-scope access was possible.
3. Restrict log queries/exports and saved dashboards.
4. Check traces, task history, retry/DLQs, backups, and vendor copies.
5. Preserve evidence per incident process.
6. Redact/purge where permitted by retention.
7. Fix provider adapters/step schemas to project metadata-only outputs.
8. Test synthetic markers across all sinks.
9. Confirm services use new credentials and old access fails.

Do not stop at fixing the UI or adding collector-tail masking. Stop raw responses from persisting at the producer.

## 21. Recovery Verification and Incident Closure Criteria

An incident may be contained yet unrecovered, or services restored while residual copies linger. Set criteria per workstream.

### 21.1. Containment Complete

- Affected credentials disabled/revoked or approved mitigations active.
- Linked sessions/grants/tokens handled per semantics.
- Further dissemination blocked.
- Persistence risks checked appropriately.
- Owners and incident commander confirm interim scope.

### 21.2. Service Recovery Complete

- Workloads clean and fresh identities verified.
- New credentials properly scoped.
- Required consumers/replicas/jobs updated.
- Providers confirm new authentications.
- Health/readiness, traffic, and business checks pass.
- Old credentials rejected or residual validity documented.

### 21.3. Data Containment Complete

- Sources and downstream copies mapped.
- Log/artifact/repository copies handled per policy.
- Backups/immutable copies have owners, access locks, and retention deadlines.
- Vendor/partner copies coordinated where needed.
- Zero plaintext secrets in routine incident tickets/summaries.

### 21.4. Incident Closure

- Timeline, decision log, and evidence references complete.
- Impact and investigation limits documented.
- Credential/identity/resource inventories updated.
- Open exceptions have owners/deadlines.
- Root causes and corrective actions assigned.
- Monitoring and regression tests added.
- Post-incident review scheduled or finished per policy.

Never mark an incident `closed` solely because a credential was revoked. Residual copies, token validity, service recovery, and corrective actions require separate tracking.

## 22. Post-Incident Review and Corrective Actions

Post-incident reviews examine how systems allowed the incident and why controls missed preventing or catching it earlier—without turning into blame games.

### 22.1. Review Questions

- How was the credential created and distributed?
- Why did it cross outside expected boundaries?
- Who could read the records and for how long?
- Did scanners/monitoring catch it; if so, who got alerted?
- What slowed down containment?
- Did inventory know every consumer and owner?
- Were provider revocation semantics properly understood?
- Did recovery require temporary permissions or manual workarounds?
- Do any residual copies or persistence remain unresolved?
- What tests could have caught this leak pre-production?

### 22.2. Categorizing Corrective Actions

| Category | Examples |
| --- | --- |
| Prevent | Workload identities, secret references, template guardrails, least privilege |
| Detect | Secret scanning, provider anomaly alerts, log marker tests |
| Respond | Runbooks, owner maps, revocation automation, break-glass |
| Recover | Replacement credential flows, canary rollouts, consumer verification |
| Govern | Retention, vendor access, audits, ownership, approvals |
| Learn | Tabletop exercises, regression tests, SLOs, post-incident reviews |

### 22.3. Action Items Need Owners and Measurable Criteria

Every action needs:

- Description of root cause/condition to fix.
- Accountable owner.
- Priority and due date.
- Affected systems/scope.
- Testable acceptance criteria.
- Dependencies and blockers.
- Completion evidence.

Avoid vague actions like "remind developers to be careful." Instead: "New service templates reject credential literals; CI tests fail if fixture markers appear in image layers, logs, or workflow outputs."

## 23. Integrating Incident Response into the Internal Developer Platform

An IDP speeds up incident response when it captures ownership, dependencies, credential references, and consumer metadata at provisioning time. Hunting for those facts mid-incident stalls containment and recovery.

### 23.1. Role of the Service Catalog

Within authorized scope, the catalog should expose:

- Service/environment owners and on-call contacts.
- Resource/secret/certificate bindings.
- Workload identities and principal references.
- Consumer lists and shared dependencies.
- Provider/issuer owners and support paths.
- Rotation/decommission operation statuses.
- Incident references and recovery states.

The catalog holds metadata, never plaintext secrets. Missing owners or consumer mappings on bindings should be flagged before reaching production.

### 23.2. Golden Paths Generate Recovery Metadata Upfront

Software templates can automatically:

1. Register service owners and technical owners.
2. Provision environment-scoped workload identities.
3. Create profile-compliant secret/certificate bindings.
4. Wire consumer references and delivery modes.
5. Register provider audit mappings.
6. Declare health/readiness verification checks.
7. Register rotation/revocation owners and support paths.
8. Link runbooks and escalation routes.

When incidents strike, the platform immediately sees which services hold the credential and how to update them.

### 23.3. Self-Service Incident Actions

Developers may be permitted to:

- Report findings or open incident requests.
- View binding/reference scopes.
- Request rotations per profile.
- Trigger verification or restarts/reloads per policy.
- Monitor recovery status and consumer coverage.

Actions like revoking production keys, disabling principals, swapping trust anchors, or revoking shared credentials demand proper authorization/approvals. Never rely on hiding UI buttons alone; APIs must enforce permissions.

### 23.4. Platform Capabilities

| Capability | Incident Support |
| --- | --- |
| Secret manager integration | Disable/revoke/rotate/version metadata |
| Identity provider | Revoke sessions, workload identities, and grants |
| PKI integration | Revoke/reissue certificates, inspect chains |
| KMS/HSM integration | Disable key operations, audit usage |
| Runtime controller | Reload/restart/reconcile consumers |
| CI/CD integration | Pause pipelines, rotate deploy credentials, rebuild artifacts |
| Observability | Incident timelines, access anomalies, verification |
| Catalog | Owners, dependencies, consumers, and statuses |

### 23.5. Metadata-Only Incident Workflow API

~~~yaml
incident:
  id: sec-incident-4812
  severity: high
  service_id: orders-api
  environment: production
  credential:
    binding_ref: orders-db-writer
    provider_credential_ref: db-login-v3
    type: database_login
  response:
    containment_state: revoked
    replacement_ref: db-login-v4
    consumer_state: verifying
    evidence_ref: audit-evt-9031
  owners:
    incident_commander: platform-security-oncall
    service_owner: orders-team
status: recovery_in_progress
~~~

Contains only references and statuses. Never place passwords, tokens, private keys, or raw provider responses inside incident workflow state.

## 24. Automating Response While Keeping Human Controls

Automation accelerates repetitive steps, yet must separate detection, decision, and privileged actions. Never let a scanner auto-revoke every regex match without context checks.

### 24.1. Automation Stages

~~~mermaid
flowchart TD
    A[Finding from scanner/provider/user] --> B[Normalize metadata]
    B --> C[Enrich service, owner, provider and consumers]
    C --> D[Classify severity and confidence]
    D --> E{Policy allows automated containment?}
    E -- Yes --> F[Execute scoped revoke/disable]
    E -- No --> G[Escalate for approval]
    F --> H[Record provider result and evidence]
    G --> H
    H --> I[Create recovery workflow]
    I --> J[Update consumers and verify]
    J --> K[Residual copy cleanup and closure]
~~~

### 24.2. Appropriate Automation

- Enrich findings with service/owner/credential references.
- Create incident records and page on-call.
- Restrict access to affected logs/artifacts per policy.
- Disable ephemeral tokens/preview identities when scope is unambiguous.
- Trigger routine rotation for credentials showing no misuse signs.
- Pause pipelines whose deploy credentials leaked.
- Collect provider audit metadata.
- Create per-consumer verification tasks.

### 24.3. Actions Requiring Review or Dual Control

- Revoking shared production database credentials.
- Disabling cloud admin principals.
- Revoking CAs/intermediates/trust anchors.
- Disabling production signing keys.
- Deleting data, backups, or archives.
- Changing organization-wide trust policies.
- Notifying customers/partners under legal obligations.

### 24.4. Idempotency and Reconciliation

Incident automation must be retry-safe:

- Every incident/action carries an operation ID.
- Record provider resource references and target generations.
- Use idempotency keys where providers support them.
- Timeouts move to `unknown`/`reconciling`, never assuming failure.
- Query provider state before repeating revokes/rotations.
- Block concurrent workflows from mutating the same credential.
- Audit actor, approval, timestamp, and outcome.

Never use plaintext secrets as operation IDs, idempotency keys, or correlation IDs.

### 24.5. Automation Must Never Unilaterally Reopen Access

Post-containment, controllers must never auto-re-enable an old credential just because health checks fail. Recovery must mint a fresh credential, verify identity/permissions, and obtain proper approval. Re-enabling is valid only when provider semantics, the incident lead, and evidence prove the credential safe.

## 25. Metrics and SLOs for Secret Incident Response

Counting raw secret findings does not measure response readiness. Measure detection-to-containment, containment-to-recovery, and verified credential/consumer coverage.

### 25.1. Suggested Metrics

| Metric | Meaning |
| --- | --- |
| Time to acknowledge (TTA) | Finding detection until owner/on-call acknowledges |
| Time to contain (TTC) | Detection until credential/access is blocked |
| Time to revoke verified | Until provider confirms old credential rejected |
| Time to service recovery | Until workloads run new identities and health passes |
| Consumer coverage | Verified consumers / total in-scope consumers |
| Unknown consumer count | Consumers missing clear owners/statuses |
| Residual copy backlog | Copies awaiting cleanup or under retention exceptions |
| Persistence findings | Secondary credentials/identities/policies discovered |
| Repeat incident rate | Incidents recurring from the same root cause |
| Runbook success rate | % of actions/runbooks completing without ad-hoc workarounds |

### 25.2. Separating Containment and Recovery SLOs

An incident may be contained rapidly yet take longer to recover across many consumers. Set distinct objectives:

- **Containment objective:** stop credential misuse risk.
- **Recovery objective:** restore service under clean credentials.
- **Evidence objective:** preserve complete audits and exposure maps.
- **Eradication objective:** address residual copies/persistence per policy.

Never collapse everything into one single MTTR; that hides exactly where the process stalls.

### 25.3. Grouping Metrics

Slice by:

- Credential type and provider.
- Environment/criticality.
- Exposure source.
- Severity and confidence.
- Shared vs. dedicated credentials.
- Consumer delivery mode.
- Manual vs. automated containment.

Never put secret values, password hashes, token fingerprints, or personal data in metric labels. Use scoped incident IDs, credential references, and reason codes.

### 25.4. Incident Dashboards

Dashboards can display:

- Open incidents by severity/owner.
- Credentials awaiting revocation or revoked.
- Pending/verified consumers.
- Service recovery state.
- Residual copy locations and retention deadlines.
- Provider API/automation failures.
- Expiring exceptions/approvals.
- Overdue corrective actions.

### 25.5. Pre-Incident Readiness Metrics

- % of services with valid owners/on-call contacts.
- % of bindings with consumer inventories.
- % of credentials with tested revocation methods.
- % of workloads supporting automated refresh/recovery.
- % of golden paths running secret scanning and marker tests.
- % of runbooks exercised on cadence.

These metrics expose operational debt before real incidents hit.

## 26. Short On-Call Runbook Template

Runbooks must be concise enough for on-call responders to act immediately while linking to deeper detail.

### 26.1. Upon Alert

1. Open incident/finding and confirm owner.
2. Never paste secrets into chat/tickets.
3. Identify credential type, provider, service/environment, and severity.
4. Check shared consumers and revocability.
5. Page security / incident commander matching severity.

### 26.2. Containment

1. Pick disable/revoke/restrict/session termination.
2. Execute at the authoritative provider.
3. Record operation ID / provider event reference.
4. Verify old credential is rejected.
5. Halt further leakage channels.

### 26.3. Recovery

1. Verify workloads/images/identities are clean.
2. Issue new least-privilege credentials.
3. Update consumers by cohort.
4. Verify live auth, authorization, and health.
5. Restore traffic gradually.

### 26.4. Eradication and Closure

1. Check for persistence and secondary credentials.
2. Handle Git/log/image/ticket/backup copies per policy.
3. Update catalog/inventory/tombstone.
4. Document impact, evidence, and residual risk.
5. Assign corrective actions and close per criteria.

## 27. Workshop: Secret Exposure Tabletop Exercise

### 27.1. Context

An IDP provisioned production `orders-api` via a golden path. It uses:

- Database password via secret binding.
- Partner API key.
- Workload identity and mTLS certificate.
- Cloud role for object storage.
- CI deploy identity.

A scanner flags a token in CI logs. Soon after, the provider alerts on anomalous access-key calls. The team does not yet know if logs shipped to APM; a weekly batch job shares the database user.

### 27.2. Tabletop Roles

- Incident commander.
- Security incident lead.
- `orders-api` service owner.
- Platform/IDP operator.
- Cloud/database provider owner.
- SRE/on-call.
- Communications/data owner.

### 27.3. Inject 1 — Scanner Finding

Scanner flags a marker/token pattern in CI logs. The group must:

- Verify the finding without copying values.
- Identify repository/job/run, audience, and downstream sinks.
- Identify credential provider and privileges.
- Set severity and incident owner.
- Decide whether to restrict logs, pause pipelines, or revoke immediately.

### 27.4. Inject 2 — Anomalous Provider Usage

Cloud provider logs API calls from an unfamiliar origin using the key ID. The group must:

- Contain the key/principal and sessions.
- Check IAM changes, resource access, and persistence.
- Determine if CI runners were compromised.
- Decide on workload identity replacement.
- Document impact and evidence.

### 27.5. Inject 3 — Shared Database Credential

`orders-api` and a nightly batch job share one DB user. The group must:

- Confirm owners and batch schedule.
- Split principals or decide emergency revocation.
- Assess service impact.
- Verify consumers after issuing fresh credentials.
- Prevent the shared compromised credential from lingering active.

### 27.6. Inject 4 — Consumer Fails to Reload

One Pod continues using the old credential post-rollout. The group must:

- Separate file delivered from process loaded.
- Check connection pools and runtime generation.
- Halt cohort advancement on health/auth failures.
- Choose restart/drain/pool rebuild.
- Keep traffic off unverified endpoints.

### 27.7. Inject 5 — Residual Copies

Old images and APM exports may contain credentials. The group must:

- Build an exposure map.
- Restrict access and preserve evidence.
- Rebuild images; handle mirrors/caches.
- Check APM vendor retention/exports.
- Record unpurgeable copies and expirations.

### 27.8. Tabletop Evaluation

Score:

- TTA/TTC and severity decisions.
- Consumer discovery coverage.
- Quality of evidence and timeline.
- Old-credential rejection proof.
- Service recovery and business checks.
- Residual copy handling.
- Clarity of owners/communications.
- Corrective actions with owners and due dates.

## 28. Metadata-Only Incident Record Example

~~~yaml
# Training example, not a real incident record.
incident:
  id: sec-incident-4812
  severity: high
  detected_at: "2026-11-01T09:15:00Z"
  declared_at: "2026-11-01T09:22:00Z"
  commander: platform-security-oncall
scope:
  service_id: orders-api
  environment: production
  credential_type: cloud_access_key
  provider_credential_ref: cloud-key-17
  exposure_source: ci_job_log
containment:
  action: disable_credential
  provider_operation_ref: op-disable-918
  old_credential_rejected: verified
recovery:
  replacement_identity: orders-api-workload-federation
  consumer_coverage: 6_of_6
  service_health: verified
evidence:
  provider_audit_ref: audit-cloud-553
  log_source_ref: ci-run-902
  residual_copies:
    - apm-export-review
    - image-cache-review
communications:
  internal_notice_ref: notice-incident-4812
status: recovery_in_progress
~~~

This record holds only references and statuses. Never place tokens, private keys, raw requests, or customer data inside incident objects.

## 29. Self-Check Questions

1. How does exposure differ from compromise and misuse?
2. Why does deleting a secret from Git not invalidate the credential?
3. What factors determine the severity of a secret exposure?
4. Who should serve as incident commander and who executes provider revocation?
5. When should you disable immediately versus splitting consumers first?
6. Why must provider audits be inspected across the exposure window?
7. Which token/session types can stay valid after an OAuth client secret is revoked?
8. Why does a shared credential expand blast radius and complicate containment?
9. How do you preserve evidence without copying plaintext secrets?
10. Why do empty access logs fail to prove a credential went unused?
11. What must be verified before restoring traffic?
12. Why is a 200 health endpoint insufficient proof of service recovery?
13. How do you hunt for secondary credentials or persistence?
14. How does handling image layers, Git clones, and backups differ?
15. When must an old public key stay trusted after signing key rotation?
16. How do legal holds affect purging logs and archives?
17. Why separate containment SLOs from service recovery SLOs?
18. Which actions require dual control or incident approval?
19. How does automation avoid accidentally revoking shared credentials?
20. Which conditions prove an incident is ready to close?

## 30. Acceptance Checklist for Secret Exposure Response

### 30.1. Detection and Triage

- [ ] Finding carries incident/finding ID, source, timestamp, and owner.
- [ ] Credential type, provider, principal, and environment identified.
- [ ] Severity reflects exposure, privileges, audience, validity, and impact.
- [ ] Exposure window and evidence confidence documented.
- [ ] Shared consumers and secondary credentials mapped.
- [ ] Incident commander and security/service owners assigned.
- [ ] Privacy/legal/compliance engaged when warranted.

### 30.2. Containment

- [ ] Credential disabled/revoked/restricted per provider semantics.
- [ ] Linked sessions, refresh tokens, grants, leases, or connections handled.
- [ ] Shared credentials have explicit owner/impact decisions.
- [ ] Pipelines, workloads, or leak paths constrained as needed.
- [ ] Old credential rejected or residual validity documented.
- [ ] Break-glass carries scope, reason, expiration, and audit.
- [ ] Zero plaintext secrets pasted into chat, tickets, command history, or reports.

### 30.3. Investigation and Evidence

- [ ] Git, CI/CD, registries, logs, traces, workflow history, chat, and backups reviewed.
- [ ] Provider audits and identity activity inspected across exposure window.
- [ ] Persistence/secondary credentials investigated relative to credential privileges.
- [ ] Evidence records source, timestamp, collector, and access controls.
- [ ] Raw evidence separated from broadly shared summaries.
- [ ] Log coverage/retention gaps documented clearly.
- [ ] Zero unauthorized tampering/deletion of evidence.

### 30.4. Recovery

- [ ] Workloads/images/identities verified clean before receiving fresh credentials.
- [ ] Replacement credentials generated inside trusted boundaries.
- [ ] Permissions/scope least-privilege and environment accurate.
- [ ] Consumers/replicas/jobs updated by cohort.
- [ ] Runtime/provider confirmed fresh authentication.
- [ ] Authorization, health/readiness, and business checks pass.
- [ ] Old credentials rejected or open exceptions documented.
- [ ] Traffic restored smoothly under monitoring.

### 30.5. Residual Copies and Communications

- [ ] Git history/forks/clones, image layers/mirrors, CI artifacts, and local copies assessed.
- [ ] Logs/traces/workflow history/downstream exports restricted and handled per policy.
- [ ] Backups/immutable copies have owners, access restrictions, and retention deadlines.
- [ ] Vendors/partners coordinated when involved.
- [ ] Internal/service-owner notices provide clear scope and next actions.
- [ ] External notifications reviewed by legal/compliance/communications owners.
- [ ] Zero raw debug bundles or credentials attached to notifications.

### 30.6. Closure and Prevention

- [ ] Containment, recovery, data cleanup, and evidence tracked independently.
- [ ] Service catalog/inventory/credential owners updated.
- [ ] Incident timeline and decision log complete.
- [ ] Residual risks/exceptions have owners and deadlines.
- [ ] Root causes and persistence findings resolved.
- [ ] Corrective actions carry acceptance criteria and due dates.
- [ ] Regression/marker tests and runbooks updated.
- [ ] Post-incident review conducted per policy.

## 31. Applied Conclusion

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, secret exposure incidents test the operational readiness of the entire chain of identities, secret managers, workloads, providers, and developer workflows. A trustworthy process begins with evidence-backed triage, mapping principals/permissions/consumers, containing at the real authenticating authority, and preserving evidence without re-leaking secrets.

Recovery must issue fresh credentials or identities inside clean boundaries, update consumers by cohort, verify live authentication/authorization, and restore traffic only when service health passes. Next, address Git history, CI logs, image layers, workflow history, downstream exports, backups, and external copies per retention/legal policies. Provider audits, old-credential rejection, and consumer verification constitute real proof—a closed scanner finding or UI deletion alone never ends an incident.

An IDP strengthens incident response when the service catalog maintains owners/dependencies, templates provision standardized identities and bindings, self-service APIs expose authorized recovery actions, controllers enforce idempotency/reconciliation, and observability measures both containment and recovery. **The objective is blocking exposed access, restoring services under clean controlled identities, and eliminating the root leak paths.**
