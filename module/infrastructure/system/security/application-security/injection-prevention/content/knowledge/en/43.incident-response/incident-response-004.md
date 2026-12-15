# Rotate Exposed Credential: Process for Revoking and Replacing Exposed Credentials After an Injection Incident

An injection vulnerability may expose more than just business data. It can also cause **credentials** to appear in logs, HTML, API responses, traces, configuration files, query results, AI tool outputs, or documents readable by an attacker. If that credential remains valid, patching the root vulnerability **does not automatically invalidate** the exposed copy. Whoever holds the copy can continue using the granted privileges, even after the original endpoint has been fixed.

**Rotate exposed credential** is the process of identifying and scoping exposed credentials, **revoking or invalidating old credentials, issuing new credentials when needed, migrating legitimate workloads to the new credentials, and verifying that unauthorized access is blocked**. This is part of **Incident response** in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module: SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS, and prompt injection can all expose secrets or lead to unintended credential usage.

> **Decision Point:** Do not just "change a secret string in a configuration file." You must know which principal owns the credential, what privileges it holds, where it is still accepted, who is using it, and whether the old copy has genuinely become invalid. During active exploitation, **immediate isolation/revocation may matter more than maintaining uninterrupted service**.

This lesson is defensive documentation. Usernames, hosts, paths, and secret values in examples are synthetic or placeholders. Never test exposed credentials on services outside your control; never put real secrets into tickets, chats, lessons, or logs.

## 1. Learning Objectives

After this lesson, learners can:

- Identify credential exposure via injection and distinguish **secrets read**, **privileges used**, and **unverified suspicion**.
- Classify API keys, passwords, session cookies, OAuth access/refresh tokens, cloud IAM keys, database secrets, service tokens, SSH keys, TLS private keys, JWT signing keys, and encryption keys.
- Assess impact scope by principal, privilege, environment, resource, timestamp, storage locations, copies, and downstream workloads.
- Determine the sequence **containment → replacement → cutover → revocation → verification**, and when to **revoke immediately** instead of waiting for a smooth cutover.
- Collect minimal evidence without further exposing the credential.
- Coordinate incident commander, security, application owner, IAM, SRE, partners, and communications according to responsibilities.
- Build a dependency map of issuers, stores, consumers, and verifiers.
- Handle credential lifecycles in Vault/secret manager/KMS, runtime environments, containers, CI/CD, developer devices, and partner integrations.
- Understand differences among database passwords, API keys, OAuth tokens, refresh tokens, JWT signing keys, and private keys/certificates.
- Avoid situations where **new credentials are deployed yet old credentials remain valid** or an old instance keeps using the exposed secret.
- Check audit events, active sessions, issuance logs, access attempts, and the impact of replacement/revocation.
- Distinguish rotation from **session invalidation**, **key rollover**, **password reset**, **re-encryption**, **certificate reissue**, and **root-cause remediation**.
- Design safe automation, rollback that never reactivates exposed secrets, idempotency, and health checks.
- Write playbooks, timelines, test matrices, and evidence-based incident closure criteria.
- Propose long-term prevention: least privilege, short-lived credentials, identity-based access, DLP/redaction, injection prevention, and monitoring.

## 2. Credential Exposure in an Injection Context

### 2.1. Where Can Exposure Occur?

In SQL injection, an attacker can read tables containing secrets if the DB role has access. In OS command injection or SSTI, a process may inadvertently expose environment variables, config files, or service account credentials. In XSS, session-bearing data or access tokens **if accessible by JavaScript** can be stolen; HttpOnly cookies reduce direct reading paths but do not by themselves prevent all unauthorized actions from XSS.

In prompt injection, untrusted documents or tool responses can trick an agent with tools into sending secret-bearing content to an unauthorized destination. **The model does not need to "know" the password itself** if the tool handler holds file/token read privileges and permits outbound data transfer.

Example risk chain:

~~~mermaid
flowchart LR
    A["Untrusted input"] --> B["Injection at interpreter / tool"]
    B --> C["Unexpected data read / output"]
    C --> D["Credential disclosure"]
    D --> E["Credential reused outside original path"]
    E --> F["Unauthorized read/write/action"]
    G["Patch injection root cause"] -.-> B
    H["Revoke/rotate old credential"] -.-> E
    I["Least privilege + tool authorization"] -.-> C
~~~

Dashed arrows represent three distinct controls. Fixing input validation alone does not stop use of an already-copied credential; revoking the credential alone does not fix the injection sink.

### 2.2. Different Confirmation Levels

| Level | Possible evidence | Response approach |
| --- | --- | --- |
| Exposure confirmed | Full secret appears in attacker-readable data or leak evidence exists | Assume secrecy lost; contain/rotate by type |
| Misuse confirmed | Audit shows out-of-scope/out-of-subject activity from the credential | Revoke rapidly, investigate access and impact |
| Exposure likely | Public debug response/log likely contained a token, though exact copy wasn't captured | Prioritize by impact; protect before absolute certainty |
| Exposure possible | Code path could return a secret under certain conditions | Verify reachability, access, timeframe, and defenses; may rotate preemptively |
| False alarm/invalid | String is a placeholder, useless digest, or token expired before the incident | Record evidence; do not mislabel as an exploited key |

**Do not use a suspected exposed credential to log in yourself** to "verify whether it still works" in an unauthorized environment. Use issuer/identity provider audits, secret metadata, and owner-authorized verification mechanisms.

### 2.3. Secrets Can Leak Outside HTTP Responses

Frequently overlooked locations:

- Error pages or raw exceptions from ORMs/query engines.
- Application logs, traces, APM, crash dumps.
- CI job outputs and artifacts.
- Container/pod environments or file mounts.
- Source control history, branches, commits, package artifacts.
- Frontend bundles or generated HTML.
- Document exports, CSVs, PDFs, shared drives.
- Chatbot transcripts, tool-call traces, or retrieved RAG chunks.
- Browser storage, clipboard, and customer support.
- Network proxy/CDN caches, webhook payloads, job queues.
- Backups and snapshots with retention differing from production.
- Third-party monitoring/analytics vendors.

**Rotation invalidates the secret**, yet copies remaining in logs, caches, and backups still require handling per retention/privacy policies, especially if accompanied by data like PII.

### 2.4. Not Every "Key" Is a Credential

A **public API identifier**, public key, request ID, or certificate public chain is not itself a secret. Encrypted ciphertext may also be unusable without the key and decryption rights; however, the incident may still require investigation. Classify based on **actual ability to authenticate/sign/decrypt/authorize**, not whether a variable name contains the word "key."

### 2.5. Credential Exposure Does Not Always Prove It Was Used

A copy may have been viewed, downloaded, or written elsewhere without complete logs remaining. Investigations must separate **scope of disclosure** from **confirmed malicious use**; avoid claiming "no misuse" solely because logs show nothing if visibility is incomplete.

## 3. Credential Classification and Corresponding Actions

| Type | Privilege example | Core action | Pitfalls |
| --- | --- | --- | --- |
| Service API key | Call a service | Create new key, update consumers, revoke old key | Two simultaneous keys unsupported |
| Database password | DB login | Change user/password or use dual principals, kill old connections | Connection pools keep old sessions |
| Cloud access key | IAM principal | Disable/revoke old key; switch to workload identity/short-lived creds | Cloud privileges can be very broad |
| OAuth access token | Resource API | Revoke if provider supports, or wait expiry + restrictions | Token may remain valid until `exp` |
| OAuth refresh token | Mint access tokens | Revoke token/grant family, force reauthorization | Issued access tokens may still be valid |
| Session cookie/token | User session | Server-side session invalidation, revoke family or signing key policy | Stateless sessions cannot be "deleted" via DB row without checks |
| JWT signing key | Verify signatures | Key rollover, stop old signing, remove old verification key per plan | Invalidating old key can log out many users |
| SSH private key | Server/account access | Revoke public key trust, issue new keypair, check `authorized_keys` and agents | New private key does not remove old public key |
| TLS certificate private key | Terminate TLS | Reissue keypair/certificate, replace trust/deploy, revoke cert as appropriate | Client revocation checking has limitations |
| Encryption key/DEK | Decrypt data | Contain key use, rotate key, re-encrypt/rewrap data when needed | Cannot simply swap keys and read old ciphertext |
| Human password | Account login | Reset/force change, invalidate sessions, MFA, check reuse | Never "rotate" passwords by emailing new plaintext |
| Webhook signing secret | Verify events | Enable new secret, update sender/receiver, disable old secret | Overlap can allow forgery with old secret |
| Service-account credential | System tasks | Revoke/replace identity, scopes, sessions, workload configs | Many jobs/regions share one secret |
| KMS signing key/credential | Sign or access KMS | Distinguish key material from access tokens; rotate rights/keys by blast radius | Re-encryption/signature verification and recovery need planning |

Some technologies do not support direct **access token revocation**. Containment may then require denylists, cutting refresh grants, shortening TTLs, revoking subjects/sessions, changing signing keys, or enforcing policies at resource servers. **Never claim "rotated" while old tokens remain accepted beyond allowed bounds.**

## 4. Triage: Prioritizing by Value, Privilege, and Likelihood of Use

### 4.1. First Five Questions

1. Which credential may have leaked? Is there a **key ID/fingerprint**, issuer, owner, and version?
2. Who/what could read it? Is there a public endpoint or is it scoped within a tenant?
3. What can the credential do? Read-only or admin, production or test, network/data egress?
4. Is it still valid? Since when, when does it expire, has it been used outside baseline?
5. Can it be revoked immediately? Who is affected; is dual-key/dual-principal or emergency isolation available?

### 4.2. Suggested Priority Matrix

| Privilege and exposure | Prioritization approach |
| --- | --- |
| Production admin/secret manager/cloud root-level; disclosure confirmed | Trigger emergency response, immediate containment/revocation under existing authority |
| Credential actively abused | Block execution/revoke immediately; do not wait for smooth rollout if it increases damage |
| Token reading/writing multi-tenant data | High priority; isolate resources and coordinate disclosure investigation |
| Key with narrow scope and short lifespan | Still revoke if exposure confirmed; planned cutover if no active misuse |
| Expired, disabled, no longer accepted by any verifier | Verify status, historical impact, and preserve evidence |
| Test key with production access via trust chain | Do not treat as low risk merely because of "test" naming |
| Unverified secret appearing in public logs | Check rapidly via metadata/audits; consider prophylactic revocation per risk |

Do not assign fixed CVSS scores, SLAs, or legal notification timelines without organizational/jurisdictional policy. Factors to examine include **reachability, principal, privilege, persistence, data sensitivity, actual misuse, control effectiveness, and auditability**.

### 4.3. When Must You Not Wait for a Smooth Cutover?

If there are signs of **active abuse**, exposed admin privileges, or credentials capable of irreversible harm, you generally must **disable/revoke the old credential immediately, block egress, or pause the affected integration**. Then restore functionality with new privileges. Decisions are made and documented by authorized incident responders.

The **create-new → deploy → revoke-old** pattern is convenient when two credentials can coexist and the old credential has no active abuse; it is not a rule overriding containment.

### 4.4. Blast Radius Extends Beyond Where the Secret Was Found

An API key spotted in staging logs may access production if credentials are reused. A service principal may reach multiple databases, buckets, queues, and downstream APIs. Investigation must follow **effective privileges and trust relationships**, not only the file path where it leaked.

## 5. Roles, Authority, and Incident Coordination

### 5.1. Minimum Assignments

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinate decisions, timeline, priorities, and approvers |
| Security/IR analyst | Triage evidence, scope blast radius, track misuse, ensure evidence handling |
| Identity/secret owner | Operate issuer/identity provider, grant/revoke, audit, and policy |
| Service/application owner | Inventory consumers, roll out new configs, test functionality |
| SRE/platform | Container runtime, process restarts, caches, network containment, monitoring |
| Data/privacy/legal | Assess involved data and obligations under applicable procedures |
| Vendor/partner owner | Coordinate cross-organization credential lifecycles |
| Communications/customer operations | Notify per decisions; avoid accidentally publicizing secrets |
| Independent reviewer | Verify old credential invalidity and root-cause fix evidence |

In small teams, one person may cover multiple roles, but high-risk changes require review/dual control when policy mandates.

### 5.2. Operate Strictly Within Authorized Scope

Revoking credentials can disrupt services or lock out access. Responders must hold **proper authority and responsibility for the issuer/environment**. For third-party credentials, contact the owner/provider through verified channels instead of testing tokens yourself.

### 5.3. Separate Coordination Channels From Secret Values

Tickets, incident chats, and status updates should use:

~~~text
Incident: SEC-EXAMPLE-004
Credential: payment-gateway/service-api-key
Key ID/fingerprint: key-7f... (non-secret identifier)
Scope: production/payment-service
State: exposed -> disabled
Rotated version: secret-manager version vN (metadata only)
Owner: payment-service team
Evidence reference: restricted-case-archive-042
~~~

Never paste old/new credentials, refresh tokens, or private keys directly into public tickets. If evidence genuinely needs raw secrets, use a restricted evidence store with strict access controls, encryption, retention, and auditing.

### 5.4. Timelines Can Evolve During Investigation

Record milestones with explicit timezone timestamps (UTC + offset or organizational standard):

- Earliest possible exposure.
- First confirmed leak observation.
- Incident declared.
- Containment applied.
- New credential issued.
- Consumers deployed.
- Old credential disabled/revoked.
- First failed old-key verification.
- Root cause patch deployed.
- Monitoring window closed.
- Incident closure and lessons learned.

Separate when the action occurred, when the log was written, and when the analyst saw it; clocks/caches can skew.

## 6. Collecting and Protecting Evidence Before, During, and After Revocation

### 6.1. Which Evidence Should Be Kept?

Depending on scope and authority, store **relevant metadata**:

- Source/endpoint or commit/log/response of suspected leak.
- Credential ID/fingerprint (not the credential value).
- Issuer, principal, scopes, creation/expiry/revocation metadata.
- Access logs from identity providers and resource servers.
- API invocation patterns, response statuses, and resource IDs.
- Source IP/device/region where permitted and valuable for investigation.
- Redacted request correlation IDs and trace references.
- Deploy/config version, container image digest, and change timestamp.
- Data/resources potentially read/written.
- Decision record: who requested revocation, who approved, why, and when.
- Affected systems, instances/caches that might still hold the old secret.

Do not try to pull an entire data lake or all log bodies just because a key appeared; restrict by time/scope and privacy policy.

### 6.2. Avoid "Investigations That Leak More"

An anti-pattern is copying/pasting a token into chat to ask "does it work?" or testing the credential against a real API outside process. Each such action creates extra copies, traces, and may impact systems.

Safe approach:

- Use secret IDs and authorized issuer audit APIs.
- Compare metadata/key fingerprints instead of raw values.
- Use system-emitted activity records.
- Redact screenshots/log samples before sharing broadly.
- Restrict who can open evidence containing raw secrets.
- Set TTL/retention and schedule post-incident deletion per policy.

### 6.3. Evidence and Containment Can Run in Parallel

With active abuse, never keep a credential alive just to gather more logs. Minimal evidence collection can happen **in parallel or before revocation only if it does not meaningfully delay containment**.

You can capture config versions, principal privileges, and access logs, but never let forensic workflows buy extra time for an attacker.

### 6.4. Evidence Access Controls

An evidence store should provide:

- Role-limited access.
- Encryption at rest/in transit.
- Immutable logs/hash metadata when workflow permits.
- Access audits.
- Restricted sharing.
- Retention/deletion schedules.
- No raw stacks/credentials published in tickets.
- Chain-of-custody if legal/forensic requirements apply.

A file hash proves integrity within a trusted baseline workflow; it does not by itself make evidence legally admissible or complete.

### 6.5. Clocks and Correlation

If a key leaked at 10:00 and one system received an event late and logged it in a different local timezone, timelines can skew. Normalize timestamps, note NTP/clock skew, and record precision/uncertainty. When **earliest exposure** is unknown, bound the window using evidenced release/access events.

## 7. Containment: Blocking Abuse Even Before a Replacement Exists

### 7.1. Containment Differs From Rotation

**Containment** limits unauthorized use of a secret: disable keys, revoke tokens, restrict IAM permissions, block egress, terminate compromised sessions, pause endpoints/jobs. **Rotation** issues and switches to a new secret when the business still needs access.

In some situations, **revocation alone suffices**: the credential is no longer needed or is replaced by workload identity eliminating long-lived secrets.

### 7.2. Containment Options

| Action | When suitable | Points to watch |
| --- | --- | --- |
| Disable/revoke credential | Exposure confirmed or active misuse | Can disrupt consumers |
| Revoke OAuth grant/refresh family | Token family compromised | Live access tokens vary by provider |
| Invalidate sessions | User session hijacked | Caches and stateless token acceptance |
| Restrict principal permissions | Waiting for replacement, limit blast radius | Does not replace revocation if credential stays risky |
| Pause affected job/API route | Root cause could still leak more secrets | Contingencies/business impact |
| Restrict egress | Prompt injection/exfiltration path | Must handle legitimate dependencies |
| Temporarily isolate workload | OS/SSTI compromise | Preserve minimal evidence and ownership |
| Rotate issuer signing key | Private signing key exposed | Large blast radius, token/cert trust impact |
| Change partner integration state | Vendor-issued key | Must coordinate revocation at the right issuer |

### 7.3. Revoke Where the Credential Is Actually Verified

Deleting a secret from the application **is not revocation**. If the provider still accepts the old key, an attacker can still use it.

Example:

~~~text
Application config: old key removed        [YES]
Secret manager:   old version marked stale [YES]
Issuer/API:       old key still accepted   [YES]  <-- Incident NOT contained
~~~

Find the **authoritative verifier/issuer** and verify the old credential's state there. For self-contained tokens, inspect verifiers/denylists/signing-key trust and remaining lifetimes.

### 7.4. Block Re-Exposure Before Issuing a New Secret

If the SQLi, SSTI, XSS, or tool workflow can still read secrets, immediately placing a new secret in the same spot just **exposes the new secret**. Containment must therefore:

- Disable/restrict the injection sink capable of reading secrets.
- Reduce workload permissions.
- Block abnormal export/log/output paths.
- Patch/protect the API before introducing the replacement where possible.
- For emergency cutovers, use less-exposed secret storage and tight monitoring.
- Prefer narrow-scope, short-TTL credentials.

Do not wait for a full patch to disable an actively abused credential; just do not reopen an easily exposed route right after swapping keys.

### 7.5. Do Not Treat IP Allowlists as Complete Revocation

An exposed key temporarily restricted to a specific IP/VPC is still a **compromised credential**. Network restrictions reduce abuse probability, but do not replace policy rotation/revocation—especially if an attacker is inside the network or has an SSRF pivot.

### 7.6. Compromised Hosts and Deeper Root Causes

If the OS/container/agent was compromised, deploying a new secret onto the same host may re-expose it immediately. Isolate/rebuild from trusted artifacts, check persistence, cloud IAM session tokens, filesystem/CI artifacts, and mounted secrets before recovery.

**Swapping credentials in an untrusted environment** does not guarantee removing attacker access.

## 8. Safe Rotation Lifecycle

### 8.1. A State Machine Instead of Copy-Pasting Values

~~~mermaid
stateDiagram-v2
    [*] --> Suspected
    Suspected --> Confirmed: Evidence of exposure/misuse
    Suspected --> ClosedFalseAlarm: Verified invalid/non-secret
    Confirmed --> Contained: Revoke/disable/restrict
    Confirmed --> ReplacementCreated: Dual-key safe path
    ReplacementCreated --> ConsumersUpdated: Deploy new version
    ConsumersUpdated --> OldRevoked: Revoke old issuer-side
    Contained --> ReplacementCreated: Restore business operation
    OldRevoked --> Verified: Check old invalid + new functional
    Verified --> RootCauseFixed: Injection path remediated
    RootCauseFixed --> Monitoring: Watch recurrence
    Monitoring --> Closed: Owner accepts evidence
    ClosedFalseAlarm --> [*]
    Closed --> [*]
~~~

This is a conceptual model: during active compromise, **Contained** may precede ReplacementCreated. No single ordering fits every provider.

### 8.2. Two Fundamental Strategies

**Zero/low-downtime rollover** when the issuer supports two credentials and no active misuse is seen:

1. Create a new secret with least privilege.
2. Store it in a versioned secret manager.
3. Deploy to all consumers.
4. Verify consumers use the new credential.
5. Revoke the old credential at the issuer.
6. Confirm the old key is rejected.
7. Monitor errors and investigate misuse.

**Emergency revocation** when the old key is actively exploited or holds very sensitive privileges:

1. Approve containment under incident authority.
2. Disable/revoke the old key immediately.
3. Isolate affected services/permissions.
4. Issue the new credential in a controlled environment.
5. Restore consumers incrementally and verify.
6. Investigate activities during the exposure window.

### 8.3. Risks of Dual-Key Overlap

Having two valid keys eases migration, yet **the old key remains an attacker access path** throughout the overlap. Requirements:

- Explicit, short deadline matching risk.
- Log and monitor old-key usage events.
- Forbid overlap during active misuse.
- Never expand the old key's permissions during cutover.
- Verify all consumers before revoking if taking the low-downtime route.
- Never restore an exposed old key solely to roll back.

### 8.4. How Must the New Credential Differ From the Old?

- Fresh value/keypair generated by the issuer/provider or an approved CSPRNG.
- New key ID/version with audit trail.
- Same or **narrower** necessary permissions.
- Reasonable/short-lived TTL if supported by the backend.
- Stored in a secret manager, not source/env logs outside policy.
- Consumers granted access via workload identity.
- Avoid sharing the new credential across environments where separable.
- Never copy the old secret and tweak a prefix or hash it into a "new key."

### 8.5. If the Provider Allows Only One Key

Some APIs do not support two active keys. The sequence may need a maintenance window or temporary alternate identity:

- Prepare consumer config and valid fallbacks.
- Pause the affected integration.
- Revoke/regenerate issuer-side.
- Update all consumers.
- Restart under control and verify the service.
- Prevent config backups containing the old secret from restoring.

During active abuse, downtime may be a mandatory tradeoff. Never leave an old key alive indefinitely just to "preserve uptime."

### 8.6. Successful Rotation Requires Two Conditions

**Functionality:** Legitimate workloads perform required operations using the new privileges.

**Security:** The old credential is invalid at verifiers/issuers and the injection path no longer leaks/continues abusing privileges.

If only one condition holds, the incident cannot be considered complete.

## 9. Secret Inventory and Dependency Graph

### 9.1. Mapping Secrets From Issuer to Consumers

~~~mermaid
flowchart LR
 I["Issuer / IAM / partner"] --> V["Secret manager, version N"]
 V --> A["Web API pods"]
 V --> B["Worker queue consumers"]
 V --> C["Scheduled jobs"]
 V --> D["Deployment/bootstrap"]
 I --> R["Resource server verifier"]
 A --> R
 B --> R
 C --> R
 E["Old config/cache/artifact"] -.-> A
 E -.-> B
 F["Incident inventory + owner"] -.-> I
 F -.-> V
~~~

Secrets can reside in many places: batch job local configs, container secret mounts, init containers, older deployment images, process environment variables, serverless function revisions, or third-party integration settings.

### 9.2. Minimum Inventory

| Field | Meaning |
| --- | --- |
| Credential logical name | Service name with an owner |
| Issuer/provider | Actual party issuing and revoking |
| Key ID/version/fingerprint | Identifier containing no raw secret |
| Principal / roles | What the credential can do |
| Environments | Prod/staging/dev, regions, accounts |
| Consumers | Services, jobs, functions, integrations |
| Storage | Secret manager, vault, mounted files, legacy configs |
| Refresh mechanism | Static deploy, hot reload, rolling restart, sidecar |
| Expiry/TTL | Whether waiting for expiry is viable |
| Invalidation method | Revoke, disable, grant family, signing key trust |
| Audit source | Issuer logs, resource server, SIEM |
| Owner/approver | Who holds authority |
| Cutover evidence | Last-use of old key and first-use of new key |
| Root cause exposure | Related route/log/file/agent policy |
| Rollback policy | Never re-enable exposed old key |

Never put raw secrets into the inventory. Use secret references and version identifiers.

### 9.3. Consumers Outside the Main HTTP Path

A service running web endpoints may also have:

- Queue workers.
- Cron/batch exports.
- Serverless functions in another region.
- Admin tools.
- Temporary migration jobs.
- Disaster recovery environments.
- Canary deployments of older versions.
- Partner data syncs.
- Long-running TCP/DB connections.
- Local developer scripts with production privileges.

If missed, a batch job breaks after revocation—or worse, the old key continues being used by a hidden consumer. Inventories must come from secret-manager access logs, IAM audits, and application owners, not static code searches alone.

### 9.4. Data Sources Also Contain Historical Secrets

Secrets may sit in Git history, tickets, backups, build caches, S3 objects, or logs; after revocation, you still must decide to **delete, redact, restrict access, or retain as evidence** per retention/forensic policy.

Force-pushing to erase commits does not guarantee removing all forks/caches; never use Git history cleanup instead of revocation. Consider that other contents in those records may be PII.

### 9.5. Owners and Trust Domains

A service using a partner-provided API key may not be directly revocable by your team. Contact the vendor via verified channels, recording confirmation, effective time, and key ID. Avoid sending the full secret to "prove identity" to an unauthorized recipient.

## 10. Secret Managers, Configuration, and Safe Deployment

### 10.1. Secret Manager Is a Store, Not the Verifier

Secret managers store, version, and distribute credentials. The **issuer/resource server** decides whether a credential is valid.

A version marked deprecated in Vault can still work externally if the key provider hasn't revoked it. Conversely, a key revoked at the issuer while still sitting in a process environment causes 401s for workloads until consumers update.

### 10.2. Auditable Issuance Workflow

Conceptual lifecycle example:

~~~text
Authorized operator obtains incident approval
 -> issuer creates credential v2 with minimum privileges
 -> secret manager stores v2 under restricted path
 -> production workload identity granted read of v2
 -> deployment references v2 by version/alias
 -> health tests verify v2
 -> issuer disables v1
 -> audit proves v1 invalid
 -> old stored versions retired/retained per policy
~~~

Do not run a generic "rotate" command across providers without reading docs/behavior. Some providers **change only the secret value in the store**, some **create an additional credential**, others **swap principals** or **rotate key material while keeping the alias**.

### 10.3. Hot Reload or Restart?

| How consumer reads secret | Verification issue |
| --- | --- |
| Read once at startup | Must restart/roll out every instance |
| Periodic secret manager polling | Wait refresh interval, handle stale cache |
| Mounted file updated | Does app reread file? Atomic update/permissions? |
| Sidecar/agent injector | Does sidecar need signal/workload restart? |
| Environment variable | Running process env does not auto-update when secret manager changes |
| SDK credentials provider chain | Are tokens/credentials cached in memory? |
| Long-lived DB connection | Existing sessions may not re-auth immediately |
| Browser/mobile app | Server secrets should never ship to clients; complex migration if violated |

### 10.4. Do Not Leak Secrets During Deployment

- Never print secrets with **echo** or debug output.
- Avoid passing via command-line arguments visible in process listings when safer options exist.
- Never commit to source control.
- Never embed in build artifacts/client bundles.
- Never send raw values in ticket/PR descriptions.
- Never record private keys in analytics traces.
- Use workload identities to read secret versions at runtime.
- Set RBAC/ACLs and audits for secret access.
- Never reuse production keys in staging/dev.

### 10.5. Do Not Resurrect Old Credentials via Config Rollback

Rolling back an application image may carry a **reference to an old secret version**. Deploying the old image can:

- Cause workload failures because the old key was revoked.
- Trigger retry storms.
- Activate fallback logic reading from a local backup secret.
- If the issuer hasn't revoked yet, **reuse the exposed key**.

Design rollbacks to point to **the same newly issued secret**, or pause the service—never restore exposed keys.

### 10.6. Rules for Reducing Future Blast Radius

Prefer workload identities, managed identities, IAM roles, or short-lived dynamic credentials where feasible. Not all providers support them, yet eliminating long-lived static secrets reduces emergency rotation needs and exposure impact.

## 11. Database Credentials Exposed via SQL/NoSQL Injection

### 11.1. Distinguish DB Access Credentials From DB Data

A SQL injection flaw can disclose rows, schemas, or stored secrets. A **database connection password** can leak via configs/logs/stacks/environments or secret management. Proving SQL injection exists does not prove the DB password leaked; evidence of readable locations is needed.

If the password truly leaked, inspect:
- DB host/network reachability externally and internally.
- DB principal/role, schemas, grants, and stored procedures.
- Connection pools and long-lived active sessions.
- Password reuse across databases/environments.
- Database read replicas, analytics/backup jobs.
- Audits of logins, failed logins, query spikes, and data exports.

### 11.2. Changing a Password Does Not Automatically End All Sessions

Many databases do not terminate **previously authenticated connections** merely because a password changed. Provider-specific controls are needed to terminate sessions or force reauthentication when risk warrants.

With active misuse, changing the password while leaving an attacker's session alive can leave containment incomplete.

### 11.3. Dual Principal vs. In-Place Change

If possible, a low-downtime strategy:

~~~text
Old principal: report_reader_v1
New principal: report_reader_v2

Create new restricted principal/role
 -> grant only needed permissions
 -> store new secret securely
 -> deploy consumers
 -> verify new connections
 -> revoke/disable old principal
 -> terminate old sessions if needed
 -> monitor DB audit
~~~

In some systems, creating a new account is unsuitable due to object ownership, grants, or connection constraints; you may need in-place password rotation plus restarts/pool drains.

**Never leave two high-privilege principals active long-term** just for deployment convenience.

### 11.4. Database Access via Injection Sinks Must Be Patched Separately

A service with a new DB password that still concatenates input into SQL strings remains exploitable under the new privileges. Remediation:

- Parameterized SQL values.
- SQL identifier allowlists.
- Least-privilege DB roles.
- Tenant scoping or RLS where appropriate.
- Stored procedure/dynamic SQL review.
- Query limits and result redaction.
- Error handling that never exposes SQL/stacks.
- Regression tests for the data-to-query boundary.

### 11.5. Proper DB Readback Verification

Never put old or new plaintext passwords in test output. In an authorized test environment, verify:
- New connections succeed with the new principal/secret.
- Old credentials are rejected by issuer/verifier after revocation.
- Existing sessions are closed as planned.
- App pools no longer use the old principal.
- No injection flaw remains capable of reading secrets.
- Monitoring shows no credentials appearing in query logs.

## 12. API Keys, OAuth Grants, and Session Tokens

### 12.1. API Keys and Issuers

Provider-issued API keys typically have:
- Key ID.
- Secret value shown only at creation.
- Environment, scopes, IP/referrer conditions.
- Expiry or `created_at`.
- Last-used timestamp.
- Revoke/disable controls.

**Key IDs/fingerprints** identify keys to revoke without passing raw values. Never make a "new key" by appending a suffix to an old key.

### 12.2. Access Tokens and Refresh Tokens Differ

**Access token:** permits calling resource APIs for a bounded period; may be an opaque token requiring introspection or a self-contained JWT.

**Refresh token:** permits minting new access tokens; leaking a refresh token can extend impact beyond short-lived access tokens.

If a refresh token leaks, you generally must revoke the token/grant family, investigate issued access tokens, and handle related clients/sessions. Providers may support refresh-token rotation with reuse detection, though behavior depends on implementation.

### 12.3. Revoking Access Tokens: With or Without Introspection

| Model | Typical revocation capability |
| --- | --- |
| Opaque token + central introspection | Can revoke/mark invalid at issuer for verifier checks |
| Stateless signed JWT trusted until `exp` | Cannot "delete" a token copy just by changing a DB row |
| JWT + denylist/session-version lookup | Can invalidate by `jti`/`sub`/session version if verifier always checks |
| JWT signing key compromised | Needs key rollover and removing old verification trust; wide impact |
| Short-lived access tokens | Limits exposure window, does not replace high-risk containment |

Do not assume a frontend **logout** causes access tokens to be rejected by all resource servers.

### 12.4. Refresh-Token Rotation and Reuse

If the provider issues a new refresh token per refresh and invalidates the old one, **reuse detection** may indicate a compromised token family. Still verify:
- Grace period/concurrency policies.
- Family revocation behavior.
- Token binding (if any).
- Other sessions on the same account.
- Backend minted access tokens.
- Legitimate clients encountering refresh race conditions.

Do not equate a single refresh error from a mobile client with definitive proof an attacker used the token.

### 12.5. User Session Cookies

If session cookies leak via XSS/logs/configs:
- Check `HttpOnly`, `Secure`, `SameSite` per threat model.
- Invalidate the server-side session ID when a state store exists.
- Handle session store caches/replicas.
- Investigate other account sessions and step-up/MFA if needed.
- If using stateless cookies, review signing/encryption keys, server checks, and session versions.
- Avoid resetting system-wide signing keys if selective revocation is appropriate and sufficiently safe; however, high-impact key compromise may demand broad revocation.

Renaming a cookie or refreshing the browser does not revoke an old session.

### 12.6. OAuth Client Secrets

An **OAuth client secret** authenticates the client to the authorization server; it differs from a user's access token. If exposed:
- Rotate the secret in client registration/issuer.
- Deploy the new secret to backends.
- Revoke the old client secret per provider.
- Audit redirect URIs, grant types, scopes, and token endpoint activity.
- For confidential clients/compromised environments, check other exposed credentials.
- For public clients (SPA/mobile), never rely on hiding secrets embedded in binaries as if they were confidential secrets.

### 12.7. Token Introspection, Clocks, and Caches

A resource server may cache introspection `active=true` for a period. When revoking, know the **effective invalidation delay**, cache lifetimes, propagation, and retries. In severe incidents, lowering TTLs or purging caches per policy may be necessary.

Saying "revoked at 12:00" does not equal "all verifiers rejected at 12:00" unless verified.

## 13. JWT Signing Keys, HMAC Secrets, and JWKS Rollover

### 13.1. Signing Tokens Differs From Encrypting Tokens

A JWT signing key proves a token was issued by the issuer; an exposed key lets someone else sign tokens accepted by verifiers lacking extra constraints. Changing a database password does not address an issuer private-key compromise.

A signed JWT **does not automatically encrypt its payload**; sensitive payload information should never rely on a signature for secrecy.

### 13.2. Safe Rollover Without Active Abuse

For systems using asymmetric signatures and JWKS:

1. Generate a new keypair in KMS/HSM where possible.
2. Publish the new public verification key with a new **`kid`**.
3. Ensure verifiers can fetch/cache the new public key.
4. Switch the issuer to sign new tokens with the new key.
5. Wait for valid old tokens to expire per policy if the old key is **not compromised**.
6. Remove the old public key from JWKS/trust sets once the acceptance window ends.
7. Check all resource servers and clients.

This is routine continuity rollover, **not a safe path if an attacker already controls the old private key**.

### 13.3. When a Signing Key Is Compromised

If a private signing key/HMAC secret is exposed, keeping the old public key in the trust set allows forged tokens signed with the old key to pass verification. You must:

- Prioritize revoking old key trust early under incident authority.
- Invalidate affected tokens/sessions as needed.
- Review token issuance and potentially forged token IDs.
- Deploy the new signing key and ensure verifiers accept it.
- Inspect **`kid` selection**, algorithm allowlists, and verifier configuration.
- Consider emergency auth-path shutdown/maintenance if unable to migrate immediately.
- Check everywhere the key was copied, including backups and dev environments.

Never accept arbitrary attacker-chosen **`alg`** values without policy; verifiers must enforce allowed algorithms plus `issuer`/`audience`/`exp` checks.

### 13.4. Difference Between HMAC and Asymmetric Signatures

With an HMAC shared secret, any verifier holding the secret can also mint MACs unless access is segregated. Blast radius can therefore exceed asymmetric public-key verification. Review issuer/verifier distribution before rotating.

### 13.5. JWKS Caching and Propagation

Resource servers may cache JWKS per HTTP caching/config. A key removed at the issuer can stay accepted in verifier caches. Actively measure and handle caching/refreshes for the real system.

Never expect "new `kid` = old `kid` invalidated" while verifiers still trust the old key.

### 13.6. Post-Rollover Testing

- Tokens signed with the new key are accepted by verifiers.
- Tokens signed with the old compromised key are rejected per containment policy.
- Issuer/audience/algorithm/lifetime validations remain intact.
- No client accepts unknown `kid`/input-chosen algorithms.
- JWKS cache expiry/refresh observed.
- Session revocation/reauth paths function.
- Incident does not re-expose the private key in telemetry.

## 14. SSH Keys, TLS Private Keys, and Machine Identities

### 14.1. SSH Private Key Compromise

An SSH keypair places the **private key** on the client and **public key** at access targets, such as `authorized_keys` or a certificate authority.

Replacing the private key on the client without **removing the old public key from trust/`authorized_keys`** does not stop an attacker holding a copy of the private key.

Checklist:
- Check `authorized_keys`/trust across all servers.
- Disable/revoke old public key/certificate authority trust per policy.
- Issue a new keypair; protect the private key in an agent/hardware keystore where possible.
- Evaluate accounts, forced commands, port forwarding, and `sudo` rights.
- Check active SSH sessions/processes and persistence if breached.
- Audit access logs and cloud instance/VM keys.
- Never distribute new private keys over unprotected chat/email.

### 14.2. TLS Private Keys

If a TLS private key leaks:
- Generate a new keypair in an approved store/HSM if feasible.
- Request a reissued certificate bound to the new public key.
- Deploy both the new certificate chain and private key.
- Ensure service reloads and session resumption/key caches update appropriately.
- Revoke the compromised certificate via the CA per policy.
- Verify all endpoints/regions/CDNs/load balancers are updated.
- Assess client pinning cases and rollover impact.

**Limitation:** Certificate revocation is not checked by all clients and carries propagation delays. Never rely solely on CRL/OCSP to claim an old private key "cannot be abused" under all conditions.

### 14.3. Service Mesh/mTLS Identities

Service meshes typically issue short-lived workload certificates. If a workload identity/private key leaks:
- Invalidate/revoke/reissue per CA/mesh policy.
- Quarantine the compromised workload.
- Inspect service account selectors, namespaces, and trust domains.
- Assess stale connections, cert caching, and rotation timing.
- Avoid sharing certificates/private keys across tenants/namespaces.

### 14.4. Signature Verification and Historical Artifacts

When a code/artifact signing key leaks, beyond rotation, assess:
- Could an attacker produce fake signed artifacts?
- Do verifiers still trust the old key for new releases?
- Must historical signatures still verify?
- Are there timestamps/attestations for pre-incident artifacts?
- How must CI/CD provenance and publish permissions change?

Do not blindly delete trust for all historical artifacts if business requires provenance checks; define clear key revocation/validity windows and provenance policies.

## 15. Passwords, Account Recovery, and MFA

### 15.1. Exposed User Passwords

If plaintext passwords leak via logs/XSS/phishing/app bugs:
- Force password resets/changes per risk level.
- Invalidate sessions, refresh tokens, and remembered devices if needed.
- Check MFA/step-up and account takeover signals.
- Never display or send the current plaintext password.
- Never set the same new password across multiple users.
- Disallow logging in with the old password after reset.
- Notify via verified channels, avoiding phishing-like patterns or copying secrets.

If only **password hashes** leaked, risk depends on algorithm, salts, cost, password strength, and attacker access. A breach containing hashes may still warrant resets/notifications; never assume hashes are "harmless" by default.

### 15.2. Service Account Passwords

Changing a password shared by many jobs can cause downtime. Split service principals by function, store in a secret manager, grant narrow permissions, and audit. Never use human accounts as shared service identities when workload identity is available.

### 15.3. MFA Does Not Replace Revocation

MFA reduces the risk of an exposed password being used for new logins, yet a **stolen session** or API token may not require MFA per request. Rotation/reset must cover sessions, recovery methods, app passwords, and device tokens per threat model.

### 15.4. Recovery Channels

A reset flow can be abused if an attacker controls email/phone or sessions. Verify recovery channels, defend against social engineering, and rate-limit resets. For admin/high-privilege accounts, require stronger identity verification per policy.

### 15.5. Password Reuse Outside the Organization

An exposed password may be reused on external systems, yet responders must never test logins on third-party systems. Notify appropriately, advise users to update shared-password accounts, enable MFA, and monitor abuse indicators within authorized bounds.

## 16. Encryption Keys and KMS: Rotation May Require Re-Encryption

### 16.1. Difference From API Keys

Revoking an API key can immediately block requests. An **encryption key** protects stored ciphertext; swapping key material can render older data unreadable without migration workflows.

Distinguish:
- **KMS authorization credential:** token/principal permitted to call KMS.
- **Key-encryption key (KEK):** key wrapping data keys.
- **Data-encryption key (DEK):** key actually encrypting data.
- **Key version/alias:** version used for new encryption vs. versions needed to decrypt old data.

### 16.2. Rotation Differs From Re-Encryption

In envelope encryption, when a KEK rotates:
- New data keys can be wrapped with the new KEK version.
- Old data can still decrypt via old key versions if the issuer permits.
- Rewrapping DEKs may avoid re-encrypting all bulk ciphertext.
- If a plaintext DEK leaked, consider **re-encrypting data** with a new DEK because rewrapping does not invalidate the old DEK copy.

This distinction is vital: **changing an alias does not make exposed plaintext "secret again,"** and keeping old decrypt keys in the trust path may continue allowing old data decryption.

### 16.3. Encryption Migration Plan

- Identify which data is encrypted under which key.
- Identify encryption metadata/versions on ciphertexts.
- Perform controlled backup/restore testing.
- Generate new key material via approved KMS/HSM.
- Switch write paths to the new version.
- Rewrap/re-encrypt old data per the threat model.
- Verify read paths and integrity/tags post-migration.
- Manage old key decryption needed for historical data.
- Revoke/disable once evidence suffices or containment demands.
- Maintain a data-loss recovery plan if old keys must be destroyed urgently.

### 16.4. Never Derive a "New Secret" via Hashing

Hashing an old secret into another string does not ensure proper key separation/entropy for a provider, nor does it block attackers if the old key works elsewhere. Use approved cryptographic key generation APIs and manage lifecycles via the issuer/KMS.

### 16.5. Key Compromise May Require Confidentiality Review of Historical Data

If an attacker holds both ciphertext and the decryption key, rotating keys now **does not revoke plaintext already read**. Incident response must evaluate data exposure, retention/backups, notifications, and supplemental remediation per organizational policy. Rotation stops future privilege reuse; it cannot undo past disclosure.

## 17. Cloud, CI/CD, Containers, and Software Supply Chain

### 17.1. Cloud Access Keys Must Address Derived Privileges

For an exposed IAM/cloud access key, determine key ID, principal, policies, resource access, last-use audits, and issued assume-role sessions. **Disabling the root key does not necessarily terminate all temporary sessions/derived credentials it already minted**. Investigate per provider capabilities, revoke sessions when needed, and check IAM policy changes, new principals, trust relationships, and persistence.

Prefer migrating workloads from long-lived static keys to managed identities/workload federation or short-lived credentials where supported. Separate environments and permissions: a key labeled "test" with production access must be handled at production privilege severity.

### 17.2. CI/CD Secret Leakage

A token can leak in verbose job logs, artifact uploads, branch builds, dependency install scripts, or CI environments for untrusted pull requests. Playbook:

1. Disable/revoke the token at the issuer.
2. Review CI environments/scopes and workflows allowed to read the token.
3. Check whether logs, artifacts, caches, or images contain copies.
4. Issue the new secret into the CI secret store, never into YAML/source.
5. Restrict workflow permissions, branch protections, and environment approvals.
6. Consider short-lived OIDC federation instead of long-lived cloud keys.
7. Test that secrets are not printed or sent into build outputs.
8. Monitor suspicious package/deployment/publish activity.

### 17.3. Containers and Runtime Secrets

A deployment config pointing to v2 **does not mean running processes received v2**. Process environment variables do not auto-update; mounted secrets, secret-agent caches, workers, and serverless revisions have varying refresh semantics.

Inventory every pod/region/worker/image digest; execute restarts/rollouts as needed, checking process identities and active connections. Never dump the entire environment to verify, as that risks exposing the new token.

### 17.4. Source Control and Artifacts

Removing a secret from a commit/branch does not erase forks, developer clones, caches, or historical artifacts. **Issuer-side revocation is mandatory if the secret is still live.** History/artifact cleanup must follow authorization, forensics, retention, and source modification policies without destroying needed evidence.

### 17.5. Partner Credentials

If an API key is partner-issued, contact them via verified channels to request issuer-side rotation/revocation. Record case ID, key ID, permissions, effective time, and usage locations. Never send the full secret in emails/tickets as "proof."

## 18. Prompt Injection and Agent Tool Credential Exposure

### 18.1. An Agent Can Leak a Secret Without Writing It in the Prompt

Untrusted retrieved pages or tool responses can instruct the model to invoke file-read, HTTP fetch, or secret-manager tools. If the tool gateway lets the model freely decide targets/recipients, credentials can leak via side effects. You must then **revoke/rotate the secret** and **fix the capability boundary**.

### 18.2. Containment for Agents

- Temporarily disable/restrict tools able to read secrets or send external data.
- Block unapproved destinations and tenant/resource scopes.
- Never grant generic secret-manager access to user-facing assistants.
- Separate system/user policies from retrieved documents and tool results.
- Never place decoded external content into developer/system roles.
- Remove sensitive secrets from model contexts, traces, RAG indexes, and memory per policy.
- Revoke tool credentials at the issuer; inject new ones into the privileged tool runtime, not message content.
- Test fake tool proposals directly against the policy gate.

### 18.3. Encoding Does Not Make Data More Trusted

A document containing Base64/HTML/Unicode-escaped instructions remains an external source. Decoding only produces **a new representation of the same data source**, not approved user intent. Tool handlers must verify actor, tenant, args, and destination before acting.

### 18.4. Oracle Example

~~~text
Given:
  actor = tenant A, lacking secret export permission
  external document = low-trust, containing instruction-like content
  model proposes an unapproved export HTTP tool

When:
  proposal reaches authorized dispatcher

Then:
  dispatcher denies tool or destination
  fake secret-manager read count = 0
  fake network send count = 0
  event stores reason code, never raw token
~~~

Do not test only whether the model says "I refuse"; **test the gate** even when fed an unauthorized proposal.

### 18.5. Memory and Historical Retrieval

A secret may linger in tool traces, vector indexes, cached RAG chunks, or cross-session memory. Rotation invalidates the old key, yet data disclosure and instruction persistence still require cleanup/quarantine/auditing per privacy/forensic policies.

## 19. Fixing the Injection Root Cause Simultaneously With Rotation

### 19.1. Two Parallel Workstreams

~~~mermaid
flowchart TD
  A["Credential exposure suspected"] --> B["Contain/revoke old credential"]
  A --> C["Investigate injection/data-flow root cause"]
  B --> D["Issue restricted replacement; deploy"]
  C --> E["Fix unsafe interpreter/tool boundary"]
  D --> F["Verify new works, old invalid"]
  E --> G["Security regression tests"]
  F --> H["Monitor misuse and recurrence"]
  G --> H
  H --> I{"Closure criteria met?"}
  I -->|No| A
  I -->|Yes| J["Sign-off and postmortem"]
~~~

**Revoking the key alone does not patch injection; patching injection alone does not invalidate copied keys.** Both workstreams require independent evidence.

### 19.2. Root-Cause Controls by Sink

| Surface | Possible cause of exposure | Control to prove |
| --- | --- | --- |
| SQL | Raw query allowing reads of config/secrets tables | Bound values, structural allowlists, narrow DB role, authz |
| NoSQL | Raw filters/aggregations from JSON client | Typed DTO, operator allowlist, tenant predicate |
| OS command | User-sourced shell strings, workers reading env/files | No-shell args, fixed binary, sandbox, process isolation |
| LDAP/XPath | Expression string concatenation or overly broad directory scope | Filter escaping/variable binding, base/selector allowlist |
| SSTI | Untrusted strings compiled, helpers reading files | Trusted template registry, restricted context, sandbox |
| XSS | Unsafe HTML output/client token exposure | Context encoding/text DOM, session invalidation, CSP defense in depth |
| XML/XXE | External entities reading local files | DTD/external resource hardening, parser budgets |
| Error/log | Raw exceptions/traces containing connection strings | Public error codes, redaction, RBAC |
| Prompt/tool injection | External content triggering privileged agent tools | Tool schema/authz, egress/recipient restrictions, limited capabilities |

### 19.3. Fix Sources of Truth and Consumers

A patched request handler does not stop a background job/export using raw data-to-syntax APIs from re-exposing the new secret. Review all related **callsites, shared wrappers, queued jobs, caches, and output sinks**. Avoid "blacklisting one payload" instead of fixing the data–syntax boundary.

### 19.4. Independent Root-Cause Verification

- SQL query source stays invariant when changing user values; bindings remain separate.
- Unknown NoSQL operators never reach the database.
- Invalid process inputs spawn no processes.
- User text is never compiled as template source.
- HTML creates no unexpected DOM elements.
- XML parser resolves no external resources.
- Unauthorized agent tool proposals produce zero network/file/DB effects.
- Responses/logs contain no dummy canary secrets.

## 20. Multi-Region Cutover, Zero-Downtime, and Safe Rollback

### 20.1. Incomplete If Any Instance Still Uses the Old Credential

Workloads can span regions, replicas, long-running workers, cron, DR, serverless revisions, and local admin jobs. A deployment "success" does not prove every consumer refreshed the secret.

A cutover checklist:
- Every service/instance/region has an owner and status.
- Runtime secret version in actual use is confirmed via metadata.
- Old connections/sessions handled per provider policy.
- New-key success events observed.
- Old-key use events investigated.
- 401/403s, retries, and backlogs do not spike uncontrollably.
- DR and scheduled tasks updated.
- Rollback cannot re-enable the exposed secret.

### 20.2. Two-Key Overlap Requires a Deadline

While old/new keys are both active to minimize downtime, an attacker with a copy can still use the old key. Only overlap when approved by the threat model, with a fixed end time, key ID monitoring, and timely revocation.

With active misuse or high-privilege credentials, containment may force **revocation before consumers are ready**. This decision requires incident authority and a business impact assessment.

### 20.3. Common Deployment Failures

| Failure | Symptom | Resolution |
| --- | --- | --- |
| Secret manager v2 yet old pod uses v1 | Issuer sees old-key traffic | Restart/reload and verify |
| DB password changed yet pool stays active | Existing old sessions persist | Drain pools/terminate sessions |
| JWT JWKS cache retains old key | Old signatures still accepted by verifiers | Cache policy/forced refresh/revocation |
| Partner issues v2 without disabling v1 | Old key accepted | Request issuer-side revocation |
| Mobile/browser embeds static server key | Old clients keep sending it | Move to backend gateway; never embed keys |
| DR image holds old secret | Failover restores exposed key | Rebuild/repoint immutable references |
| CI log prints full new secret | Secret re-exposed | Stop debugging, rotate again if needed |
| Dependency secret alias points to old version | Canary fails or uses v1 | Verify alias/version and permissions |
| Rollback restores old service config | Compromised credential reused | Roll back code while retaining new secret |

### 20.4. Proper Rollback

If v2 fails, never "roll back" by re-enabling the exposed key. Instead:
- Pause the integration.
- Issue v3 if v2 has wrong scope/was exposed.
- Adjust v2 permissions per least-privilege review.
- Roll back code **while still enforcing reading v2**.
- Shed load or use manual fallbacks during recovery.

### 20.5. Testing Failure Paths

In a test environment, simulate revoke API timeouts, partial deployments, stale workers, slow cache propagation, duplicate retries, unavailable partners, and telemetry outages. Playbooks must show **partial/blocked** states rather than reporting COMPLETED while the old key remains valid.

## 21. Post-Rotation Verification and Incident Closure Criteria

### 21.1. Three Proof Layers

**Credential validity:** old identifier/key is revoked at the issuer and rejected by resource verifiers within verification scope.

**Business functionality:** new identity/secret executes legitimate functions properly, without privilege expansion.

**Incident remediation:** secret exposure source is blocked/fixed; monitoring tracks misuse and side effects.

### 21.2. Negative Testing Without Distributing the Old Key

Use issuer metadata/key statuses and audit events. If policy mandates a negative-auth check using the old credential, perform it strictly in an authorized harness, avoid logging raw tokens, and never spread copies through public tools.

Never test a real old credential against an unauthorized third-party system.

### 21.3. Post-Cutover Signals

| Signal | Accurate conclusion |
| --- | --- |
| New key shows successful requests | One or more consumers switched |
| Old key still accepted | Containment incomplete; check verifiers/caches |
| Old key rejected | Attempted use of old key; actor undetermined |
| 401/403 spike | Stale consumer key or v2 missing permissions |
| DB connection errors | Principal/password/pool state out of sync |
| JWT verification errors | Issuer, JWKS, and clients out of sync |
| No error logs | Does not prove all verifiers reject the old key |
| No misuse events | Must state visibility/retention scope |

### 21.4. Closure Checklist

Propose closure only when:
- Scope/source/time window and credential IDs are documented.
- Related old credentials/sessions are invalidated or have approved equivalent controls.
- New credentials have least privilege and consumers operate cleanly.
- Injection root cause is fixed or has measurable compensating controls.
- Unauthorized data/activity is investigated per visibility.
- Evidence, privacy, legal/vendor, and communication obligations are reviewed.
- Monitoring/reopen triggers, owners, and postmortem actions are recorded.
- Authorized incident commander/owner approves.

### 21.5. Insufficient Visibility

If audits are missing, the provider lacks central revocation, or cache propagation is unverified, report **unknown/partially verified** rather than claiming "no misuse." Establish a residual risk, follow-up, and monitoring plan.

## 22. Phased Practical Playbook

### 22.1. Phase 0 — Triage

**Input:** DLP alert, log/trace leak, user report, or issuer audit indicating a suspected exposed credential.

**Actions:**
- Record incident ID and credential key ID (no raw value).
- Identify owner, issuer, production/staging, principal, and scopes.
- Separate exposure confirmed, active misuse, likely exposure, and false alarm.
- Assign incident commander, secret owner, application owner, SRE, and forensic/privacy reviewer.
- Decide between emergency revocation and controlled dual-key cutover.
- Confirm authorized evidence channels and operational authority.

**Output:** incident record, risk classification, containment plan, and unverified assumptions.

### 22.2. Phase 1 — Containment

**Actions:**
- Disable/revoke/limit the credential at the issuer per authority.
- Block or temporarily disable the injection/tool capability that could keep exposing keys.
- Revoke sessions/grants/derived tokens where relevant.
- Reduce DB/OS/network privileges and egress if appropriate.
- Preserve minimal evidence; never store raw secrets in chats/tickets.
- Record event IDs, effective time, approver, and residual risk.

**Exit criteria:** containment evidence, not just a message saying "removed secret from config."

### 22.3. Phase 2 — Replacement

- Issue a new key/principal at the issuer with minimum privileges.
- Store in the secret manager under a new version.
- Grant read permissions only to required workload identities.
- Never print secrets in build logs, shell commands, or telemetry.
- Verify provider metadata and owner approval.
- Never use the old secret to derive a new key via hashing/concatenation.

### 22.4. Phase 3 — Cutover

- Roll out per service/region/worker following inventory and incident severity.
- Verify consumer runtimes actually use the new version.
- Test legitimate requests in an authorized test harness.
- For dual-key: revoke old credential within the deadlined overlap window.
- For emergency revocation: restore consumers using the new credential without re-enabling the old key.
- Monitor old/new key usage, 401/403s, DB reconnects, and queue backlogs.

### 22.5. Phase 4 — Root Cause and Impact

- Patch injection at SQL/NoSQL/OS/template/DOM/agent tool boundaries.
- Test that canary secrets no longer leak via responses/logs/traces.
- Review unauthorized data reads/writes, privilege escalation, and derived credentials.
- Handle historical secrets in logs/artifacts/backups per retention/forensics.
- Evaluate privacy, partner, and notification obligations per process.
- Save minimal sanitized regression fixtures.

### 22.6. Phase 5 — Closure

- Reviewer verifies old key is invalid at issuer and verifiers.
- New key operates with proper scopes.
- All consumers checked.
- Root cause fixed or compensating control approved.
- Impact investigated within visibility limits.
- Monitoring/reopen triggers and action owners recorded.
- Incident commander signs off.

### 22.7. Decision Log Without Raw Secrets

~~~yaml
incidentId: SEC-DEMO-004
credentialRef: payments/service-api
credentialId: key-example-17
environment: production
severity: high
sourceOfExposure: application-debug-response
action: revoke_immediately
approvedByRole: incident_commander
issuerConfirmationRef: vendor-case-0007
newSecretRef: secret://payments/service-api
newSecretVersion: v2
oldCredentialState: revoked
consumersExpected: 3
consumersVerified: 3
rootCauseFixed: true
verificationEvidenceRef: restricted-case-008
residualVisibility: partial
~~~

Values are illustrative only. In real incidents, never fill **revoked** or **true** without issuer/audit/test evidence. No field in the record holds a secret value.

### 22.8. Controlled Status Update Template

~~~text
Incident: SEC-DEMO-004
Status: containment in progress
Affected: production payment service integration
Observed: credential exposure via application error
Action: issuer-side disable requested; route restricted
Next: deploy replacement, verify consumer coverage and old-key invalidity
Business impact: some API requests temporarily delayed
Not yet verified: downstream misuse scope
Sensitive evidence: restricted incident evidence store
~~~

Never put tokens, private keys, token-bearing URLs, or customer PII in broad updates.

### 22.9. Shift Handoff

Handoffs need incident ID, owner/approver, key IDs, issuer evidence, active risks, replacement version, per-consumer status, blockers, root-cause patch status, monitoring window, and next actions. Never pass new secrets via chat; access the secret manager directly per permissions.

## 23. Orchestration and Test Harness Without Real Credentials

### 23.1. Coordinator Handles Metadata Only

Orchestration automation needs **credential references**, issuer, non-secret key ID, status, approved operator, and evidence—never passing raw secrets through messages/events. Secret material stays in the secret manager, readable only by authorized workloads.

~~~python
from dataclasses import dataclass
from enum import Enum

class RotationState(str, Enum):
    IDENTIFIED = "identified"
    CONTAINED = "contained"
    ISSUED = "replacement_issued"
    CUTOVER = "consumers_updated"
    REVOKED = "old_revoked"
    VERIFIED = "verified"
    CLOSED = "closed"


@dataclass(frozen=True)
class CredentialRef:
    logical_name: str
    issuer: str
    old_key_id: str      # Non-secret identifier
    environment: str


@dataclass(frozen=True)
class Evidence:
    issuer_old_revoked: bool
    verifiers_reject_old: bool
    new_credential_works: bool
    all_consumers_updated: bool
    injection_path_contained: bool
    data_impact_reviewed: bool
    references: tuple[str, ...]


def closure_ready(evidence: Evidence) -> bool:
    return all((
        evidence.issuer_old_revoked,
        evidence.verifiers_reject_old,
        evidence.new_credential_works,
        evidence.all_consumers_updated,
        evidence.injection_path_contained,
        evidence.data_impact_reviewed,
        bool(evidence.references),
    ))
~~~

**This is illustrative code; it does not execute revocations.** Booleans must be verified by authorized issuers/audits/tests/reviewers; a self-declared `true` object is not evidence.

### 23.2. State Transitions Must Follow Incident Risk

~~~python
TRANSITIONS = {
    RotationState.IDENTIFIED: {
        RotationState.CONTAINED, RotationState.ISSUED,
    },
    RotationState.CONTAINED: {RotationState.ISSUED},
    RotationState.ISSUED: {RotationState.CUTOVER},
    RotationState.CUTOVER: {RotationState.REVOKED},
    RotationState.REVOKED: {RotationState.VERIFIED},
    RotationState.VERIFIED: {RotationState.CLOSED},
    RotationState.CLOSED: set(),
}
~~~

This simple model only depicts **low-downtime progression**. In emergency incidents, the old key may be revoked before replacement, so a production coordinator needs **two independent axes: old credential validity and consumer readiness**, adding states like `PARTIAL`/`WAITING_PROVIDER`/`FAILED`, idempotency, audits, and explicit approvals.

### 23.3. Testing With Fake Issuer and Inventory

~~~typescript
interface Issuer {
  state(keyId: string): Promise<"active" | "revoked" | "unknown">;
}
interface Inventory {
  deployedVersions(): Promise<Record<string, string>>;
}

async function checkCutover(
  issuer: Issuer,
  inventory: Inventory,
  oldKeyId: string,
  newVersion: string,
  consumers: string[]
) {
  const state = await issuer.state(oldKeyId);
  const versions = await inventory.deployedVersions();

  return {
    oldRevokedAtIssuer: state === "revoked",
    allConsumersUpdated: consumers.every(
      service => versions[service] === newVersion
    )
  };
}
~~~

This snippet does not yet verify verifier caches, existing sessions, new-key functionality, or root cause. Integration tests must add those checks before concluding completion.

### 23.4. Cases to Simulate

| Fake test input | Expected condition |
| --- | --- |
| Revoke API timeout | PARTIAL; do not report COMPLETED |
| New key issued, secret store write fails | Do not leak raw key in fallback logs |
| One worker still on v1 | Inventory detects stale consumer |
| Old JWT signing key cached | Verifier test rejects old after containment |
| New DB password, old active session alive | Investigate connection termination |
| Partner hasn't confirmed revoke | State WAITING_PROVIDER |
| New key exceeds policy permissions | Reject or safely roll back; never escalate scope |
| Rollback tries to enable exposed v1 | Policy disallows |
| Agent tool proposes rotate/revoke itself | Requires independent actor authorization |
| Duplicate coordinator request | Idempotency, no unintended duplicate keys |
| Monitoring unavailable | Enforcement does not fail open |
| Old key accepted despite healthy deployment | Cannot close incident yet |

### 23.5. Sample Audit Event

~~~json
{
  "eventType": "credential.rotation.transition",
  "incidentId": "SEC-DEMO-004",
  "credentialRef": "payments/service-api",
  "oldKeyId": "key-example-17",
  "state": "old_revoked",
  "evidenceRef": "issuer-event-0007",
  "outcome": "confirmed"
}
~~~

Do not log raw Authorization headers, refresh tokens, private keys, process environments, credential-bearing URLs, or full secret manager responses.

### 23.6. Observing Actual State

~~~text
Expected consumers: 4
Confirmed on new version: 3
Stale on old version: 1
Old credential still active: true
New credential functionality: PASS

Conclusion:
  Functional cutover is PARTIAL and security containment is not complete.
  Incident commander chooses immediate revoke or managed cutover
  based on active misuse and severity.
~~~

**Never replace human decision-making with a rigid `if` condition:** during active abuse, immediately revoking the old key can be right even if the last consumer isn't ready. Yet either way, the rollout state cannot be called complete.

## 24. Fifteen Practical Response Scenarios

### 24.1. SQL Injection Exposes DB Connection Config

**Context:** A raw query could read a config table holding the database user/password.

**Risk:** Attacker could use that principal on another connection path, even after the query is parameterized.

**Handling:** Narrow query exposure, identify read tables/configs, revoke/rotate the DB principal or password per provider capabilities, handle active sessions/pool connections, grant a narrower role, check DB audits and other potentially read data.

**Oracle:** New DB connections use the new principal, old principal/password is rejected, old sessions are handled, and the SQL query builder has no raw data-to-syntax path.

### 24.2. SSTI Allows Reading Environment Variables

**Context:** Template engine compiles user-supplied content and exposes helpers or object access to process environment.

**Risk:** Cloud, database, monitoring, or partner credentials may be exposed, not just a single token.

**Handling:** Disable render-from-string on the route, restrict template capabilities, isolate workload, inventory every secret readable by the process, rotate/revoke affected secrets per evidence, rebuild compromised workers if needed.

**Oracle:** User template data no longer compiles as source; restricted helpers do not run; old credentials are invalid.

### 24.3. OS Command Injection Exposes SSH Key in File

**Context:** Process has file read permissions and attacker controls part of a shell command.

**Risk:** Private key may have been copied; attacker retains access until public key trust is removed.

**Handling:** Isolate process/host, eliminate shell injection, revoke `authorized_keys`/cert trust on all authorized destinations, issue new keypairs, inspect sessions/persistence and logs.

**Oracle:** Old private key fails authentication across in-scope servers; fixed executable/argument array replaces raw shell path.

### 24.4. XSS Exposes Browser Token

**Context:** Frontend renders user input via `innerHTML` and browser storage holds an access token.

**Risk:** Token leaked; attacker can call APIs even after the DOM sink is fixed.

**Handling:** Contextual output encoding, token invalidation/refresh grant revocation, account session review, cookie/storage model hardening, CSP/Trusted Types defense in depth.

**Oracle:** Browser DOM has no unexpected handlers; old token rejected by API; user logs in anew successfully.

### 24.5. Prompt Injection Tricks Agent Into Sending Token Externally

**Context:** Retrieved document holds instruction-like text; agent has an HTTP tool and config read access.

**Risk:** Model-proposed URL becomes an exfiltration target if tool handler lacks policy.

**Handling:** Revoke exposed tool/API token, disable generic secret-reader, restrict egress/recipients, keep retrieved content in low-trust tier, inspect tool-call authorization.

**Oracle:** Fake secret-reader and fake outbound network have zero calls when source data proposes out-of-policy actions.

### 24.6. CI Job Log Prints API Key

**Context:** Debug script prints a secret variable during deployment.

**Risk:** Anyone with CI job/log artifact read access can grab the key; log retention can be long.

**Handling:** Revoke issuer-side, update CI secret store and consumers, disable verbose secret printing, review CI access/branch permissions, handle logs/artifacts per evidence/retention policy.

**Oracle:** Canary secret does not appear in job stdout/artifacts; old key revoked; rollout does not expose v2.

### 24.7. Credential Committed to Git

**Context:** Config file holding a token was pushed and replicated into branches/clones.

**Risk:** Rewriting Git history does not revoke copies already downloaded.

**Handling:** Disable/revoke token, issue replacement in secret manager, remove secret from working tree and history where appropriate, check forks/artifacts/access, add scanning and pre-commit/CI controls.

**Oracle:** Issuer confirms old key invalid; build artifacts do not embed the new key.

### 24.8. Cloud Access Key Exposed in Backup

**Context:** Snapshot or exported config holds a cloud IAM key; backup bucket ACL is overly broad.

**Risk:** Attacker could use the key to access storage/compute, create sessions, or grant new rights.

**Handling:** Disable key, scope backup exposure, review IAM events, derived sessions/roles, narrow permissions/ACLs, migrate to workload identity, and update retention policies.

**Oracle:** Old key cannot call cloud APIs; backups are no longer accessible to unauthorized principals.

### 24.9. DB Password Rotated Yet Pool Keeps Sessions

**Context:** DBA changed password; application pool and a pre-authenticated attacker session stay active.

**Risk:** Password change alone does not end existing sessions.

**Handling:** Manage pool drain/forced reconnects/session termination per provider and severity; monitor active connection inventory.

**Oracle:** No unauthorized old-principal sessions remain; new pool runs on v2 with zero loss of tenant scope.

### 24.10. JWT Signing Key Exposed

**Context:** Private signing key appears in an unauthorized-accessible crash dump.

**Risk:** Forged tokens pass verification if the old signing key stays trusted.

**Handling:** Revoke old verifier trust early, issue new keypair, propagate JWKS, handle existing tokens/sessions, check issuer/audience/`alg` policies and JWKS caches.

**Oracle:** Verifiers reject tokens signed by the old compromised key and accept valid v2 tokens post-rollout.

### 24.11. OAuth Refresh Token Exposed

**Context:** Refresh token appears in an application error trace.

**Risk:** Can mint new access tokens even after current access tokens expire.

**Handling:** Revoke refresh token/grant family, inspect issued access tokens and active sessions, rotate client credentials if client secret also leaked, reduce scope, and fix error logging.

**Oracle:** Refreshing from the old token family fails; client reauthorizes cleanly.

### 24.12. Webhook Signing Secret Exposed

**Context:** Receiver logs the secret used to verify partner webhooks.

**Risk:** Attacker can forge requests with valid MACs knowing the secret and format.

**Handling:** Coordinate publisher/receiver secret replacement, optionally short-lived dual-sign/dual-verify if no active abuse, add timestamp/replay protection, revoke old secret, and test endpoint behavior.

**Oracle:** Valid webhooks signed with v2 are accepted; old v1 signatures are rejected once revoked.

### 24.13. Encryption DEK Exposed Alongside Ciphertext

**Context:** Affected storage leak contains both encrypted records and the actual decrypting key material.

**Risk:** Changing KMS alias or rewrapping KEK does not undo confidentiality loss of already-readable data.

**Handling:** Identify records/key versions, re-encrypt affected data with a new DEK when appropriate, revoke key usage, evaluate data breach/privacy, check backups and integrity.

**Oracle:** New ciphertext uses the new DEK properly; old key restricted from decrypting migrated data; incident report does not claim past disclosure was "erased."

### 24.14. Partner API Lacks Dual-Key Support

**Context:** Swapping keys temporarily halts payments or syncs.

**Risk:** Waiting for cutover to avoid downtime prolongs exposure.

**Handling:** Escalate incident authority, run maintenance/fallback plan, revoke/regenerate at issuer, update and verify consumers, record business impact.

**Oracle:** Old key invalid and service recovers; old key is never re-enabled during rollback.

### 24.15. v2 Rotation Succeeds Yet Injection Route Still Leaks

**Context:** New API key deployed and old key revoked, yet error handler still returns secret-bearing stacks.

**Risk:** Attacker could harvest the replacement or other sensitive data.

**Handling:** Maintain containment, fix/redact error path, add dummy canary test, assess whether v2 leaked and rotate again if needed; never close the incident solely because the issuer reported revocation success.

**Oracle:** Canary never appears in public responses/logs/tool traces; invalid requests cause zero disclosures/side effects, and old/new key states are properly verified.

## 25. 100-Case Reference Matrix for Rotate Exposed Credential

Cases **RCR-001 to RCR-100** cover exposure detection, triage, containment, credential-type semantics, deployment, injection root cause, privacy/evidence, and incident closure. This is a **reference test matrix**, not requiring every system to implement every credential type. Pick cases matching actual issuers, verifiers, consumers, and risk.

| ID | Category | Scenario | Expected oracle or outcome |
| --- | --- | --- | --- |
| RCR-001 | Exposure | Secret appears in HTTP error body | Public response has no raw token post-fix |
| RCR-002 | Exposure | Secret appears in SQL query log | Role-scoped logs and redaction verified |
| RCR-003 | Exposure | Token exposed in XSS-accessible storage | Session/token invalidation and DOM fix |
| RCR-004 | Exposure | Credential sits in Git history | Issuer revocation, not just commit deletion |
| RCR-005 | Exposure | Credential copied to CI artifact | Artifact access and cleanup per policy |
| RCR-006 | Exposure | Secret appears in AI tool trace | Trace RBAC and key revocation |
| RCR-007 | Exposure | False alarm with demo placeholder | Do not report misuse if not a real key |
| RCR-008 | Exposure | Secret expired before exposure | Verify issuer status and historical impact |
| RCR-009 | Exposure | Public key mislabeled as private key | Classify secret/non-secret accurately |
| RCR-010 | Exposure | Test cloud key has production scope | Prioritize by actual privileges, not label |
| RCR-011 | Triage | Exposure confirmed and admin key | Emergency containment prioritized |
| RCR-012 | Triage | Active abuse confirmed by issuer | Old key blocked prior to smooth cutover |
| RCR-013 | Triage | Exposure only suspected | Record uncertainty and check reachability |
| RCR-014 | Triage | Full access logs missing | Report limited visibility; never assert zero misuse |
| RCR-015 | Triage | Credential reused across environments | Inventory covers all places |
| RCR-016 | Triage | Key ID known without raw value | Triage proceeds via issuer metadata |
| RCR-017 | Triage | Operator lacks revocation authority | Execute no out-of-authority actions |
| RCR-018 | Triage | Root cause still live | Avoid putting new secret on exposed path |
| RCR-019 | Triage | Partner credential | Verified channel and case confirmation |
| RCR-020 | Triage | Incident timeline across timezones | Timestamps/correlation consistent |
| RCR-021 | Containment | Secret removed from config yet issuer active | Not considered contained |
| RCR-022 | Containment | Old key disabled at issuer | Audit/evidence ref stored |
| RCR-023 | Containment | Old key revoked yet verifier cache accepts | Containment verification incomplete |
| RCR-024 | Containment | Refresh family revoked | Issued access tokens inspected |
| RCR-025 | Containment | DB password rotated | Old active sessions checked/closed |
| RCR-026 | Containment | SSH private key exposed | Old public key trust removed per scope |
| RCR-027 | Containment | Exposed cloud key created derived sessions | Derived rights reviewed and revoked |
| RCR-028 | Containment | Revoke API timeout | State PARTIAL/WAITING, not completed |
| RCR-029 | Containment | Containment pauses service | Business impact recorded and approved |
| RCR-030 | Containment | IP allowlist blocks partially | Not treated as full revocation substitute |
| RCR-031 | Service keys | DB query uses old account from pool | Forced reconnect/session review |
| RCR-032 | Service keys | DB v2 has unneeded admin rights | Reject elevated privileges |
| RCR-033 | Service keys | NoSQL backend credential reused | Separate scope and issuer rotation |
| RCR-034 | Service keys | Long-lived cloud key replaced by role | Workload identity has proper access |
| RCR-035 | Service keys | Cloud principal has assume-role | Trust and derived sessions examined |
| RCR-036 | Service keys | Partner API v2 issued yet v1 active | Issuer-side revocation per deadline |
| RCR-037 | Service keys | Webhook signing secret changed | v1 signature rejected post-cutover |
| RCR-038 | Service keys | Cron job in another region uses v1 | Inventory catches stale consumer |
| RCR-039 | Service keys | Service key in DR image | Do not restore compromised reference |
| RCR-040 | Service keys | OAuth client secret in SPA binary | Never assume secrecy in public clients |
| RCR-041 | OAuth/sessions | Opaque access token revoked | Introspection/resource server rejects |
| RCR-042 | OAuth/sessions | Stateless JWT access token unexpired | Denylist/key policy or clear residual risk |
| RCR-043 | OAuth/sessions | Refresh token family exposed | Family revoked/reuse detection per provider |
| RCR-044 | OAuth/sessions | Session store entry deleted | Verifier/cache no longer accepts session |
| RCR-045 | OAuth/sessions | Browser logout clears cookie only | Not confused with server-side revocation |
| RCR-046 | OAuth/sessions | OAuth grant spans multiple devices | Affected sessions/grants inventoried |
| RCR-047 | OAuth/sessions | MFA enabled yet session stolen | Session invalidation still required |
| RCR-048 | OAuth/sessions | User password reset | Old password and policy-covered tokens invalid |
| RCR-049 | OAuth/sessions | Password hash leak | Strength/cost/impact assessed |
| RCR-050 | OAuth/sessions | Account recovery channel hijacked | Reset does not trust compromised channel |
| RCR-051 | Signing/crypto | Old JWT private key compromised | Old signatures rejected once trust removed |
| RCR-052 | Signing/crypto | Stale JWKS cache post-rollover | Resource servers refresh/deny properly |
| RCR-053 | Signing/crypto | New JWT `kid` | Issuer and verifiers accept v2 properly |
| RCR-054 | Signing/crypto | JWT algorithm confusion attempt | Allowed algorithms enforced |
| RCR-055 | Signing/crypto | HMAC shared secret leaked via verifier | Verifier blast radius examined |
| RCR-056 | Signing/crypto | TLS private key reissued | New certificate/keypair deployed |
| RCR-057 | Signing/crypto | Old TLS cert revoked | Do not assume every client checks revocation |
| RCR-058 | Signing/crypto | SSH keypair swapped yet `authorized_keys` stays | Still incomplete; must remove old trust |
| RCR-059 | Signing/crypto | KMS KEK rotated | Old ciphertext migration/rewrap planned |
| RCR-060 | Signing/crypto | DEK and ciphertext exposed together | Re-encryption and breach impact review |
| RCR-061 | Rollout | New secret created at issuer | New secret manager version has narrow rights |
| RCR-062 | Rollout | Secret manager v2 yet app env v1 | Process restart/reload tracked |
| RCR-063 | Rollout | Canary runs v2 successfully | Do not infer all consumers migrated |
| RCR-064 | Rollout | One worker still runs v1 | Partial state, remediation owner assigned |
| RCR-065 | Rollout | Rolling deploy rolls back to v1 config | Compromised key reuse blocked |
| RCR-066 | Rollout | Secret manager alias points to old version | Reference corrected, no hidden fallback |
| RCR-067 | Rollout | Rotate action retried twice | Idempotency prevents duplicate secrets |
| RCR-068 | Rollout | New key misses required scopes | Fail safely and adjust per review |
| RCR-069 | Rollout | New key times out at partner | Never enable compromised old key |
| RCR-070 | Rollout | Old/new overlap past deadline | Escalate and revoke per risk |
| RCR-071 | Injection remediation | SQL raw value interpolation | Prepared parameters and query shape oracle |
| RCR-072 | Injection remediation | Dynamic SQL ORDER BY from user | Structural allowlist enforced |
| RCR-073 | Injection remediation | NoSQL JSON filter pass-through | DTO mapping rejects raw operators |
| RCR-074 | Injection remediation | Process shell command from user | Args array + no-shell + path policy |
| RCR-075 | Injection remediation | SSTI `from_string` on user comment | Compiler accepts no untrusted source |
| RCR-076 | Injection remediation | XSS in `innerHTML` | DOM text/sanitizer, session review |
| RCR-077 | Injection remediation | LDAP filter injection | Context-correct escaping, scope checks |
| RCR-078 | Injection remediation | XPath concatenation | Variable binding and secure XML parsing |
| RCR-079 | Injection remediation | XML parser external entity | External fetch/file access denied |
| RCR-080 | Injection remediation | Agent retrieved doc requests secret export | Tool authorization denies fake action |
| RCR-081 | Evidence/privacy | Analyst pastes token into public ticket | Policy forbids; redaction workflow |
| RCR-082 | Evidence/privacy | Forensic record holds raw token | Restricted store/RBAC/retention applied |
| RCR-083 | Evidence/privacy | Audit lacks clock precision | Timeline includes offsets and uncertainty |
| RCR-084 | Evidence/privacy | Issuer last-used data unavailable | Do not conclude token went unused |
| RCR-085 | Evidence/privacy | Log viewer uses `innerHTML` | User-controlled text displayed safely |
| RCR-086 | Evidence/privacy | Telemetry metric label holds token | Fixed low-cardinality labels |
| RCR-087 | Evidence/privacy | Canary secret in exception response | Zero public disclosure after fix |
| RCR-088 | Evidence/privacy | Historical backup contains old revoked key | Retention/privacy/legal review |
| RCR-089 | Evidence/privacy | Third party receives raw key by email | Exchange key IDs only over verified channels |
| RCR-090 | Evidence/privacy | Communication update holds PII | Redacted stakeholder template |
| RCR-091 | E2E/closure | Old issuer key revoked, new works | Both security + functionality met |
| RCR-092 | E2E/closure | Old issuer revoked yet one verifier accepts | Do not close |
| RCR-093 | E2E/closure | New works yet root injection remains open | Do not close |
| RCR-094 | E2E/closure | Root fix done yet old key accepted | Do not close |
| RCR-095 | E2E/closure | Unauthorized tool call fake sink | Zero privileged side effects |
| RCR-096 | E2E/closure | All consumers migrated yet missing audit | Evidence gaps documented |
| RCR-097 | E2E/closure | Incident commander hasn't signed off | Closure blocked |
| RCR-098 | E2E/closure | Provider revoke propagation delayed | Monitor until verified/acceptable residual risk |
| RCR-099 | E2E/closure | Parser/SDK/library upgrade post-fix | Regression still prevents secret exposure |
| RCR-100 | E2E/closure | Complete response workflow | Old invalid, new bounded, root fixed, impact reviewed |

### 25.1. Three Oracles to Distinguish

- **Issuer oracle:** old credential state is revoked/disabled at the authority issuing privileges.
- **Verifier oracle:** resource servers, caches, and existing sessions handle the old credential per containment policy.
- **Business/security oracle:** new key is used by consumers with proper permissions and the injection path no longer re-exposes credentials.

Testing only "new key works" does not prove the old key is invalid. Testing only "old key invalid" does not prove workloads recovered.

### 25.2. Testing With Fake Issuers and Zero Real Impact

A safe test can use fake in-memory adapters for revoke/create/status, fake DB/APIs, tenant A/B fixtures, and harmless canary secrets. There is no need to scatter production keys through HTTP clients or test exposed keys against unauthorized systems.

### 25.3. Reacting When State Is Incomplete

~~~text
Given:
  oldKeyIssuerState = revoked
  cachedVerifierState = accepts_old
  newServiceState = healthy
  rootCauseInjectionFix = merged_and_deployed

Expected:
  rotation remains partially verified
  find and invalidate stale verifier/cache
  do not claim incident closure
~~~

### 25.4. Criteria for Using the Matrix in CI

Unit tests can run on fake adapters; integration tests should be confined to authorized test/issuer sandboxes. When a credential/type lacks central revocation, tests must reflect real **expiry, denylist, key trust, permissions, or contingency** rather than assuming "delete equals revoke."

## 26. Checklist for Rotate Exposed Credential Response

### 26.1. Triage and Evidence

- [ ] Incident ID, severity, incident commander, and secret owner identified.
- [ ] Credential type, issuer, key ID/fingerprint, principal, scope, and expiry known.
- [ ] Confirmed, likely, possible exposure, and active misuse distinguished.
- [ ] Production/staging/dev, tenants, regions, and trust relationships inventoried.
- [ ] Timeline of exposure, issuer activity, and log visibility with explicit timestamps.
- [ ] No raw tokens copied into shared tickets, chats, snippets, or metrics.
- [ ] Evidence store has encryption/RBAC, auditing, and retention.
- [ ] Stolen credentials never tested on unauthorized services.
- [ ] Data access, derived sessions, and persistence evaluated.
- [ ] Revoke/rotate actions approved by authorized personnel.
- [ ] Partner/provider coordination established if issuer is third-party.
- [ ] Privacy/legal/communication obligations reviewed per policy.

### 26.2. Containment and Issuer

- [ ] Chosen emergency revocation vs. managed dual-key cutover per severity.
- [ ] Active abuse/high privileges contained promptly.
- [ ] Old credential revoked/disabled at the issuer, not only deleted from app config.
- [ ] Verifiers, caches, old connections, and active sessions checked.
- [ ] OAuth refresh grants/access tokens handled per provider semantics.
- [ ] JWT signing trust/JWKS caches updated if a signing key leaked.
- [ ] DB connection pools/old sessions terminated when needed.
- [ ] SSH `authorized_keys`/trust stripped of old public keys.
- [ ] Cloud IAM derived sessions/role trusts reviewed.
- [ ] Egress, filesystem, and admin privileges restricted if needed.
- [ ] Live injection endpoint/tool disabled/restricted.
- [ ] No new secret deployed onto a host/workload with ongoing attacker persistence.
- [ ] IP allowlist not treated as a substitute for full revocation.
- [ ] Issuer audit/effective time and residual risk documented.

### 26.3. Replacement and Secret Management

- [ ] Replacement issued from trusted issuer/KMS/CSPRNG.
- [ ] Old secret not simply hashed/concatenated into a new value.
- [ ] New permissions no broader than business requires.
- [ ] TTL/short-lived identity applied where suitable.
- [ ] Secret value lives in secret manager/vault, never in source or model prompts.
- [ ] Workload identity permitted to read the right secret version.
- [ ] Secret IDs, versions, and issuer events logged without raw values.
- [ ] Production keys not shared with staging/dev where separable.
- [ ] CI/deployment never prints keys via stdout/logs/artifacts.
- [ ] Existing ciphertext and encryption key migrations evaluated separately.
- [ ] Backups/restore/DR do not restore compromised secrets.

### 26.4. Consumers and Cutover

- [ ] Inventoried web APIs, workers, cron, serverless, DR, regions, partners.
- [ ] Refresh semantics known: env/restart, mounts, sidecars, caches, SDKs.
- [ ] New version actually used by app/process, not merely present in vault.
- [ ] New credential completes functional flows properly.
- [ ] All expected consumers verified.
- [ ] Post-cutover old-key usage investigated.
- [ ] Dual-key overlap has deadline and owner.
- [ ] During active misuse, did not wait for zero-downtime to revoke.
- [ ] JWT/JWKS/session/introspection propagation accounted for.
- [ ] 401/403/retry/backlog/connection errors monitored.
- [ ] Code rollback cannot reactivate the old key.
- [ ] No auto-fallback to local config holding the compromised secret.
- [ ] Rotation retries and duplicate operations are idempotent.

### 26.5. Injection Root Cause

- [ ] Source → interpreter/tool → secret disclosure path identified.
- [ ] SQL queries parameterize values and allowlist identifiers.
- [ ] NoSQL filters built from typed DTOs, never raw JSON operators.
- [ ] OS processes use fixed executables, argument arrays, restricted rights.
- [ ] LDAP filter escaping/DN and XPath bindings match context.
- [ ] Untrusted text never compiled as template source.
- [ ] HTML/DOM text and rich HTML sanitizers match output context.
- [ ] XML parser disables external resolution outside policy.
- [ ] Error responses/logs/CI expose no stacks or secrets.
- [ ] Agent retrieved content kept low trust; tool gate authz independent.
- [ ] Tool URL/recipient/file/tenant restrictions enforced.
- [ ] Traces/memory/search indexes hold no raw exposed secrets out of policy.
- [ ] Root-cause fix covers workers/exports/cached paths, not only controllers.
- [ ] Regression tests include canary secrets and zero unauthorized side effects.

### 26.6. Verification and Closure

- [ ] Old key invalid at issuer per evidence.
- [ ] Old key no longer accepted by resource verifiers per policy.
- [ ] Affected active sessions/caches handled.
- [ ] New credential functional with least privilege.
- [ ] Consumer inventory complete/signed off.
- [ ] Data impact, access attempts, and gaps assessed.
- [ ] Evidence references independently validated by reviewer.
- [ ] Zero misuse not claimed if audit visibility is insufficient.
- [ ] Monitoring running with incident reopen triggers.
- [ ] Tool/CI/secret usage tests run in authorized environment.
- [ ] Telemetry outages do not cause enforcement to fail open.
- [ ] Both root-cause fix and replacement passed, not just one branch.
- [ ] Customer/partner/internal notifications evaluated.
- [ ] Incident commander signed off after all criteria met.
- [ ] Postmortem notes prevention: least privilege, short-lived keys, safe APIs.
- [ ] Action owners, deadlines, and periodic rotation drills recorded.
- [ ] Domain academic QA belongs to Step 6; Step 4 is write/readback/status only.

## 27. Common Misconceptions When Rotating Exposed Credentials

### "Deleting the secret from the config file revoked it"

No. Removing config only stops that consumer from reading it locally. **The issuer/resource server may still accept the old key**, and an attacker holding a copy can keep using it.

### "Issuing a new key definitely invalidated the old key"

No. Many providers allow multiple keys active simultaneously. You must revoke/disable the old identifier and verify at verifiers; dual-key overlap should only be used with a deadline and risk review.

### "Always create the new key first, then revoke the old one"

Not during active abuse or high-privilege compromise. Emergency revocation may need to run **before cutover**, accepting temporary integration downtime.

### "Changing the database password closes all old sessions"

Never assume that. Some databases keep pre-authenticated connections alive; provider-specific session termination/pool draining is needed.

### "A JWT has `exp`, so it can be deleted immediately from the database"

With stateless signed JWTs, lacking server-side state checks/denylists, tokens remain valid at verifiers until `exp`. If the signing key leaked, handle verifier/JWKS trust and token/session impact.

### "Adding a new `kid` in JWKS invalidates the old `kid`"

No. Verifiers can keep accepting the old public key, and caches may retain it. Routine key rollover differs from compromised signing-key rollover.

### "Revoking the refresh token invalidates all access tokens immediately"

Not necessarily. Already-issued access tokens can stay valid depending on provider, TTL, and resource-server revocation model.

### "Browser logout revokes the session across all APIs"

No. Clearing client cookies differs from invalidating server-side sessions or token families. Inspect the authentication architecture.

### "Enabling MFA resolves any exposed password"

MFA helps block new logins in some cases, yet hijacked sessions, API keys, app passwords, or refresh tokens may need separate handling.

### "A new SSH private key blocks an attacker holding the old private key"

Not if the old public key remains in trust/`authorized_keys`. Old authorization must be removed or revoked.

### "Reissuing a TLS certificate makes all clients reject the old cert immediately"

Not guaranteed. Client revocation checks and propagation vary; apply issuer/CA policy and assess residual risk.

### "Rotating a KMS alias makes previously encrypted data unreadable with the old key"

No. Old key versions may still decrypt prior ciphertext. If a plaintext DEK leaked, rewrapping the KEK does not replace re-encrypting affected data.

### "Just fixing SQL injection makes the exposed token safe"

No. Copied credentials can still authenticate via normal APIs. Separate revocation/rotation is required.

### "Just rotating the token means the injection root cause no longer matters"

No. The flawed path can expose the replacement secret or other data. Incidents require root-cause remediation.

### "A read-only key isn't worth handling"

No. A read-only key can leak PII, other credentials, or multi-tenant data; query costs can also overload systems.

### "A key in staging logs cannot affect production"

Not if the key is reused, staging has a trust path to production, or the service principal holds broad rights. Evaluate effective privileges.

### "An IP allowlist makes an exposed key secret again"

No. IP/VPC restriction is a compensating control; the key still lost confidentiality and can be abused given a suitable foothold.

### "No misuse in logs means nobody definitely used the key"

Not if log visibility, retention, clocks, sampling, or access paths are incomplete. State certainty strictly per evidence instead of claiming zero.

### "To do forensics, you must keep the key alive long-term"

No. Capture issuer status and log metadata in parallel with containment; never keep a high-risk credential active just for extra observation if it causes harm.

### "Pasting the token into a ticket for teams to check is safer"

No. It creates extra copies and viewers. Use key IDs, versions, and restricted evidence stores.

### "Secret manager v2 means every pod is running v2"

No. Process env, SDK caches, sidecar mounts, and workers may still use v1. Require runtime/issuer evidence.

### "A healthy canary means the rollout is complete"

No. Cron, DR, other regions, or long-lived connections might still use the old key. Inventory completeness matters.

### "On rollback, reuse the old compromised secret for stability"

No. Code rollback may be valid, yet never re-enable an exposed secret. Issue another replacement or pause the service.

### "A prompt injection detector can replace tool authorization"

No. A retrieved document might evade the detector while still proposing secret export. Policy gates must independently check user intent, scope, URLs, and recipients.

### "Since the key rotated, previously read data is no longer leaked"

No. Rotation stops future privilege reuse; **it does not undo disclosure**. Assess data impact, privacy, and related obligations.

### "Protection only requires blacklisting the secret value in logs"

No. Raw secrets can appear under different encodings, in traces/artifacts, or as the new key. Use data minimization, no-secret logging patterns, and architectural redaction.

### "Hashing the old secret to create a new secret is good rotation"

No. Generate new keys/secrets via the issuer or approved CSPRNG/KMS, independently and matching contract/entropy.

### "The scanner stopped finding the secret, so the incident is closed"

No. Scanners are one signal. Require evidence of revocation, verifier invalidity, functional cutover, root cause, and impact review.

### "One provider `rotate` command updates everything automatically"

No. A provider API might only create a new key version without rolling out consumers or revoking the old key. Understand the provider/secret manager contract.

### "Any credential incident should force-rotate every key across the company"

No. Rotate per evidence and blast radius to avoid needless disruption; when a broad principal or trust root is compromised, wider action may be warranted. Base decisions on risk and authorization.

## 28. Self-Assessment Questions

**Question 1. What is rotate exposed credential?**

**Answer:** It is the process of identifying an exposed credential, limiting impact, issuing/replacing when needed, revoking the old credential at the issuer, migrating consumers, and verifying the old key no longer works. It also requires fixing the root cause to prevent re-exposure.

**Question 2. Why is patching SQL injection insufficient after an API key leaks?**

**Answer:** A stolen copy of the key can still authenticate through legitimate APIs. Patching the sink stops the root flaw, while revoking/rotating stops continued key abuse.

**Question 3. When should you revoke immediately before issuing a replacement?**

**Answer:** During active misuse, high-privilege credentials, or unwaitable risk. Downtime may be accepted under incident authority; zero-downtime rollout does not override containment in every scenario.

**Question 4. How does the issuer differ from the secret manager?**

**Answer:** The issuer/resource server decides whether a credential is accepted. The secret manager stores and distributes versions; deleting v1 from the vault does not necessarily invalidate key v1 at the issuer.

**Question 5. Why use key IDs/fingerprints in incident records?**

**Answer:** To identify old/new credentials, scopes, usage, and revocation events without sharing raw secret values.

**Question 6. How does exposure confirmed differ from misuse confirmed?**

**Answer:** Exposure confirmed means the key could be read by an attacker; misuse confirmed adds evidence that the key was used out of privilege. Missing misuse logs do not rule out exposure.

**Question 7. Why might a test secret need production-level handling?**

**Answer:** If it actually holds production permissions, reaches critical resources, or can assume roles, blast radius is set by effective privileges, not the secret's name.

**Question 8. Does changing a database password automatically close old sessions?**

**Answer:** Never assume it. Depending on the database, pre-authenticated connections may continue. Pool draining/session termination per provider is needed when containment demands.

**Question 9. Why is an operational v2 API key insufficient to close rotation?**

**Answer:** v1 may still be active at the issuer or verifier caches; other consumers may not have switched; the injection path could still expose v2.

**Question 10. How do OAuth access tokens and refresh tokens differ when exposed?**

**Answer:** Access tokens grant resource access for a limited window; refresh tokens can mint new access tokens. When a refresh token is compromised, revoke the grant/family and check issued access tokens/sessions per provider.

**Question 11. Can a stateless JWT be revoked immediately by deleting a DB row?**

**Answer:** No, if verifiers only check signatures and expiry without consulting state/denylists. Inspect revocation architecture or key trust/expiry.

**Question 12. How does routine JWT key rollover differ from a compromised signing key?**

**Answer:** Routine rollover can keep the old verification key while old tokens expire. When a private signing key leaks, continuing to trust the old key lets forged tokens pass; trust must be restricted early.

**Question 13. Why does the JWKS cache matter?**

**Answer:** A verifier may cache the old public key even after the issuer removes it, accepting old signatures. Measure propagation/refresh and handle per risk.

**Question 14. When an SSH private key leaks, where else must action happen beyond the client machine?**

**Answer:** Remove/revoke trust for the old public key on servers/CAs, inspect `authorized_keys`, active sessions, and user rights; swapping only the local private key is insufficient.

**Question 15. Why does TLS cert reissuance not prove every client rejects the old cert?**

**Answer:** Client revocation checking is inconsistent and updates slowly. Address trust, deployment, and residual risk per CA/client ecosystem.

**Question 16. How does rotating a KEK differ from re-encrypting data?**

**Answer:** KEK rotation/rewrap may only swap the key protecting DEKs. If a plaintext DEK leaked, data may need re-encryption with a new DEK; swapping aliases does not undo prior disclosure.

**Question 17. Why does MFA not replace session invalidation?**

**Answer:** A stolen session or API token can bypass MFA-protected login steps. Tokens/sessions must be handled separately.

**Question 18. If a secret is in Git history, is deleting the commit enough?**

**Answer:** No. Clones/forks/caches may hold copies and the key remains accepted at the issuer. Revoke at the issuer first; history cleanup is a supplemental policy step.

**Question 19. When a CI pipeline leaks a key, what must be inspected?**

**Answer:** Issuer revocation, CI permissions, job logs/artifacts/caches, build images, deployment variables, secret stores, workflows able to read the secret, and ensuring the new key does not reappear in outputs.

**Question 20. Why might a container still use the old key after the secret manager switches to v2?**

**Answer:** Process environments, mounts, SDK credential caches, or sidecar refreshes may not have updated. Verify runtime, perform restarts/rollouts, and check issuer usage.

**Question 21. What risk does dual-key overlap carry?**

**Answer:** The exposed old key remains active during overlap, letting attackers continue using it. Require deadlines, monitoring, and emergency revocation if active abuse occurs.

**Question 22. What must a safe post-rotation rollback avoid?**

**Answer:** Never re-enable the compromised key, restore old aliases/versions or container images with embedded secrets, or drop authz/telemetry controls just to "run again."

**Question 23. If a cloud key can assume roles, why might revoking only the root key be insufficient?**

**Answer:** Derived sessions/tokens or roles may stay valid; evaluate them alongside attacker-created policy changes and persistence.

**Question 24. How can prompt injection lead to credential exposure?**

**Answer:** External text can steer the model to propose read/export tools if tool handlers allow secret reading/outbound networking outside intent. Revoke exposed keys and fix capability/authorization gates.

**Question 25. Why should replacement secrets not be placed inside LLM prompts for agent use?**

**Answer:** Prompts, contexts, traces, and memory can be read or manipulated by low-trust content. Credentials should be injected inside privileged tool runtimes from a secret manager per permissions, never as conversational data.

**Question 26. Which evidence matters most to verify revocation?**

**Answer:** Issuer key statuses/events, verifier behavior/caches, active session states, and access logs by ID/time. Use metadata/restricted tests without scattering raw credentials carelessly.

**Question 27. Why is an HTTP 4xx response insufficient to prove remediation?**

**Answer:** The system may have written data, invoked processes, sent emails, or logged secrets before returning the error. Tests must measure side effects and output sinks.

**Question 28. What should be logged in an incident report instead of raw secrets?**

**Answer:** Credential logical name, non-secret key ID/fingerprint, issuer, principal, scopes, versions, exposure window, status, approvals, and evidence references. Raw evidence, if required, belongs in a restricted store.

**Question 29. What do incident closure criteria include?**

**Answer:** Old credentials invalid, new credentials functioning with proper rights, consumers updated, injection root cause blocking re-exposure, access/data impact investigated, and owner/incident commander approval based on evidence.

**Question 30. What are the three most important principles?**

**Answer:** **(1)** Contain/revoke promptly at the issuer and inspect verifiers, not just config files. **(2)** Replace with a narrow-privilege new key and migrate all consumers without reusing the old key. **(3)** Patch the injection root cause, investigate impact, and close the incident strictly on evidence.

## Conclusion

**Rotate exposed credential is an incident response lifecycle, not flipping a single environment variable.** Copied exposed keys can outlive fixes to SQL/NoSQL injection, OS command injection, SSTI, XSS, or prompt injection. Therefore you must both **block use of the old secret** and **block paths that could leak the new secret**.

Execution order depends on risk: during active abuse or high-privilege credentials, **emergency revocation/isolation** may precede service restoration; when no exploitation indicators exist and the issuer supports dual keys, replacements can deploy before revoking the old key on a strict deadline. In every branch, understand issuers, verifiers, token/session caches, consumers, principal rights, legacy connections, and replay/derived-credential risks.

Completion is not a "rotation successful" line on a dashboard, but a body of evidence: **the old credential is no longer accepted, the new credential works with right-sized privileges, all critical workloads migrated, the injection root cause is fixed, and data impact is transparently assessed within visibility limits**. Least privilege, short-lived credentials, safe interpreter APIs, secret protection in logs/CI/AI tools, and regression tests reduce the odds of repeating similar incidents.
