# Secret Access Auditing

**Secret access auditing** is the practice of recording, protecting, analyzing, and reviewing events related to accessing secrets in a system. Every event must indicate which identity requested which operation on which secret, at what time, from which workload or source, with what outcome, and under which policy decision. The goal is to help organizations detect unauthorized access, investigate incidents, demonstrate compliance, and confirm that access rights remain aligned with job functions.

Secrets can include database passwords, API tokens, client secrets, SSH private keys, TLS private keys, signing keys, encryption keys, password peppers, or credentials used to call a KMS/HSM. Auditing therefore requires coordination across the secret manager, IAM, KMS/HSM, workload platform, logging system, and SIEM. A log entry that merely states "secret read" without identifying principal, resource, operation, and outcome is insufficient for investigation.

This lesson belongs to **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, chapter **Secrets and Keys**. It connects secret access auditing with the cryptographic key lifecycle—generation, provisioning, storage, usage, backup, rotation, revocation, and destruction—while addressing symmetric cryptography, asymmetric cryptography, KMS/HSM, access control, and auditing.

## 1. Why Audit Secret Access?

Secrets often grant direct access to critical data or sensitive actions. A service password can open a database; an API token can provision cloud resources; a private key can sign transactions or authenticate servers. If a secret is read by an unauthorized principal, the impact can extend far beyond the secret storage system itself.

Auditing answers key operational and investigative questions:

- Who or which workload requested to read a secret?
- Which secret or version was accessed?
- Was the request allowed or denied?
- Which identity, role, or session did the principal authenticate with?
- From which workload, environment, address, or device did the request originate?
- Was an approval, ticket, or business justification attached to sensitive operations?
- Who created, altered policies, granted rights, rotated, disabled, or deleted a secret?
- Was there anomalous access before, during, or after an incident?
- Where was an exposed credential accessed or used?

Without a trustworthy audit trail, an organization struggles to distinguish normal activity from secret theft, bound impact scope, and prove that access is controlled.

## 2. Distinguishing Secret Access Audits from Application Logs

Application logs typically describe business processing state. Secret access audits record authorization decisions and operations on confidential resources. The two log types complement each other and are not interchangeable.

| Telemetry Type | Example | Purpose |
|---|---|---|
| Secret access audit | Workload `orders-api` reads version 7 of database credential secret; decision allow | Know who accessed a secret and the access outcome. |
| IAM audit | Role assigned to a service account; policy modified | Know who altered identities and permissions. |
| KMS/HSM audit | Key `orders-data-kek` executes decrypt or unwrap | Know which cryptographic operations ran on keys. |
| Application log | Database connection failed with authentication error code | Understand business impact without logging credentials. |
| Workload/security telemetry | New container started, anomalous process, token exchange | Provide context about the workload performing the access. |

A secret manager may record that an application fetched a password, yet not necessarily know whether that password succeeded in logging into the database. Database audits may record which principal connected, yet not know which secret manager issued the password. Correlate sources using request IDs, workload identities, timestamps, secret references, and key IDs.

## 3. Distinguishing Control Plane and Data Plane

Secret management platforms typically have two categories of operations:

- **Control plane:** creating secrets, altering metadata, updating policies, granting/revoking permissions, rotating versions, disabling, or deleting resources.
- **Data plane:** reading secret values, fetching versions, using tokens, unwrapping keys, or executing cryptographic operations.

Both categories must be audited. An attacker may not read a secret immediately; they may modify a policy to grant themselves access and read it later. Auditing only read operations causes organizations to miss critical preparatory steps.

~~~mermaid
flowchart TD
    A["Principal / workload"] --> B["IAM authentication"]
    B --> C["Secret manager policy"]
    C --> D{"Decision"}
    D -- "Allow" --> E["Secret data plane: read/version"]
    D -- "Deny" --> F["Denied access event"]
    E --> G["Secret access audit"]
    F --> G
    H["Control plane: policy / grant / rotate / delete"] --> G
    I["KMS / HSM operation audit"] --> J["Central audit pipeline"]
    G --> J
    J --> K["SIEM / detection / investigation"]
~~~

Control-plane auditing reveals which configurations changed; data-plane auditing reveals when secrets were requested for use. During investigations, reconstruct the chain of events from privilege changes to secret reads and subsequent operations.

## 4. Defining the Scope of Secrets to Audit

Before configuring logging, maintain an inventory to know where secrets reside and which systems can access them. Typical scope includes:

- Centralized secret managers or vaults.
- KMS/HSM and key management services.
- Kubernetes Secrets, CSI secret mounts, and workload identity integrations.
- Database credentials, password vaults, and credential brokers.
- CI/CD secret stores, deploy tokens, and signing credentials.
- Cloud access keys, API tokens, OAuth client secrets, and refresh tokens.
- SSH keys, TLS certificates/private keys, and code-signing keys.
- Secrets stored in configuration files, legacy systems, or devices.

Each secret should have minimum metadata: stable resource ID, owner, purpose, environment, tenant/scope, classification, version, issuing source, consuming systems, and retention policy. This metadata allows audit events to link back to assets without logging secret values.

Not all sensitive data is a secret. Public certificates or usernames may require integrity and privacy protection yet do not share the same semantics as passwords or private keys. Proper classification sets appropriate audit levels.

## 5. Events That Should Be Recorded

Event categories should cover both lifecycle and access control:

| Event Group | Examples |
|---|---|
| Authentication | Principal vault login, token exchange, session open/close |
| Read/access | Reading a secret, fetching a version, mounting a secret, resolving a reference |
| Denied access | Rejected due to missing role, wrong tenant, or policy |
| Enumeration | Listing secrets, searching metadata, browsing paths |
| Create/update | Creating a secret, writing a new version, updating metadata |
| Permission change | Granting/revoking roles, editing policies, changing ACLs |
| Rotation | Starting, completing, or failing a rotation |
| Disable/revoke | Disabling a version, revoking a credential, revoking sessions |
| Delete/destroy | Deleting a secret, scheduling destruction, destroying keys |
| Export/backup/restore | Exporting a secret, creating a backup, restoring a version |
| Break-glass | Using emergency privileges or emergency access |
| Administrative | Changing audit configuration, retention, or logging destinations |

Record both successful and failed operations. A burst of denied requests can indicate secret enumeration or misconfigured credentials. Omitting denied events loses a vital detection signal.

## 6. Designing a Consistent Event Schema

Audit events should follow a stable schema that is easy to search and correlate across systems. An event can include:

| Field | Meaning |
|---|---|
| `eventId` | Unique ID of the event |
| `eventTime` | UTC timestamp recorded by the source |
| `eventType` | Action type such as `secret.read` or `policy.update` |
| `outcome` | `success`, `denied`, or `failure` |
| `principalId` | Stable ID of user/service account/workload |
| `principalType` | Human, service, workload, admin, or emergency identity |
| `authContext` | Authentication mechanism, role/session, and assurance level as appropriate |
| `resourceId` | Secret/key ID; never the secret value |
| `resourceVersion` | Requested or modified version |
| `operation` | Read, list, create, rotate, delete, unwrap, etc. |
| `source` | Workload, cluster, namespace, host, or client |
| `networkContext` | IP/zone/device context if needed and permitted for storage |
| `policyDecision` | Policy/rule/version that decided allow/deny |
| `requestId` | ID correlating with other requests or traces |
| `reason` | Standardized business reason or error code |
| `approvalRef` | Ticket/approval ID for operations requiring approval |

Not every event carries every field. The schema should allow inapplicable fields to be null or omitted, yet never omit principal, resource, operation, timestamp, or outcome on sensitive access events.

## 7. Example Audit Event for a Secret Read

The JSON example below captures metadata for a secret read. No password/token value appears in the event:

~~~json
{
  "eventId": "evt-01J8Q7K6M3",
  "eventTime": "2026-11-28T03:15:22.418Z",
  "eventType": "secret.read",
  "outcome": "success",
  "principal": {
    "id": "spiffe://prod.example/ns/orders/sa/orders-api",
    "type": "workload",
    "role": "orders-db-reader"
  },
  "resource": {
    "id": "secret://production/orders/database-credential",
    "version": "7",
    "classification": "restricted"
  },
  "operation": "read",
  "source": {
    "cluster": "prod-cluster-a",
    "namespace": "orders",
    "workload": "orders-api",
    "instance": "pod-7f6d9"
  },
  "policy": {
    "decision": "allow",
    "policyId": "policy-orders-runtime",
    "policyVersion": "12"
  },
  "requestId": "req-8b2f91",
  "reasonCode": "runtime-secret-injection"
}
~~~

Resource names, principals, and IDs in the example are illustrative. In production systems, use stable identifiers resolvable in inventory without revealing secret values.

## 8. Recording Denied and Failed Access

Denied events carry investigative value equal to successful events. Distinguish between:

- **Denied:** policy evaluated and rejected the request.
- **Failed:** request did not complete due to technical faults such as timeout, backend unavailability, or invalid requests.
- **Authentication failure:** principal could not be authenticated or presented an invalid credential.

Example denied event:

~~~json
{
  "eventType": "secret.read",
  "eventTime": "2026-11-28T03:18:02Z",
  "outcome": "denied",
  "principalId": "spiffe://prod.example/ns/reporting/sa/report-api",
  "resourceId": "secret://production/payments/provider-token",
  "operation": "read",
  "policyDecision": "deny",
  "reasonCode": "missing-role",
  "requestId": "req-1f903a"
}
~~~

Never log raw requests containing invalid tokens or wrong passwords in audits. Log sanitized error codes, authentication failure categories, and caller sources. When logging every failure, enforce rate limits and protect the pipeline from flooding.

## 9. Identifying Principals: Users and Workloads

Audits are useful only when they identify who performed an action. Avoid logging generic usernames like `admin`, `app`, or `root` when more stable IDs are available.

For human users:

- Stable user ID, not merely display name.
- Identity provider and tenant/organization.
- Role, group, or privilege context at access time.
- MFA/assurance context when required by policy.
- Session ID or authentication event ID.

For workloads:

- Workload identity or service account ID.
- Cluster, namespace, service, and environment.
- Instance/pod/container identity when needed for investigation.
- Metadata-level identity issuer, token audience, and token lifetime.
- Deployment/version or release ID to correlate with application changes.

Never rely on IP addresses as the primary identity. IPs change, are shared behind NAT, or are obscured by proxies. Combine principal IDs, workload identities, and network context.

## 10. Recording Resources and Versions

Audit events must specify which secret was accessed. Display names can change; stable resource IDs make historical queries reliable.

Record:

- Secret resource ID or key ID.
- Version read, created, disabled, or deleted.
- Environment/tenant scope.
- Owner and purpose if metadata is available.
- Operation type and outcome.

Never log secret values, passwords, private key bytes, plaintext DEKs, or tokens. Avoid logging purposeless hashes of secret values: hashes of low-entropy secrets can aid offline guessing. If a fingerprint is needed to compare versions, use a dedicated evaluated mechanism with restricted access that does not replace secret manager version IDs.

## 11. Auditing Secret Listing and Searching

Read operations are not the only sensitive actions. Being able to list secret names or metadata can reveal architecture, system names, tenants, environments, and credential types.

Audit:

- Listing all secrets or a path/prefix.
- Searching by tag, owner, or environment.
- Listing versions and statuses.
- Reading sensitive metadata.
- Exporting inventory lists.
- Querying permissions or policies associated with secrets.

Runtime workloads typically only need access to specific resources, not permission to enumerate the entire vault. Broad listing or sudden spikes can signal reconnaissance.

## 12. Auditing Policy and Permission Changes

Permission changes can pave the way for future secret access. Control-plane events should record:

- Who created, edited, or deleted a policy.
- Which principal/role was granted or revoked privileges.
- Which resource/path/tenant scope was affected.
- Which operations were granted: read, list, write, rotate, export, delete, or admin.
- Policy versions before and after the change.
- Approval/ticket and justification.
- Enforcement outcome and effective timestamp.

Do not store only the latest policy. Retain history so investigators can see who expanded privileges, which privileges existed at access time, and what changed right before an incident.

For sensitive actions such as granting read access to all production secrets, require approval or dual control. Policy authors should not inherently be the sole approvers granting themselves access.

## 13. Auditing Rotation, Revocation, and Destruction

Rotation and destruction are also security events requiring traceability. Record:

| Activity | Fields to Include |
|---|---|
| Rotation start | Secret/key ID, old version, target version, actor, reason |
| Rotation success | New version, activation timestamp, updated consumer systems |
| Rotation failure | Failing step, error code, version states, retry/reference |
| Revoke/disable | Resource/version, actor, policy/approval, impact |
| Delete | Resource ID, timestamp, retention/soft-delete state |
| Destroy | Key ID/version, destruction request, approval, backend confirmation |
| Restore | Restored version, approver, backup source, target environment |

Never log key material during rotation or backup. Audits should reflect which versions were created/revoked and how states changed so investigators can determine where old secrets remained in use.

## 14. Linking Secret Manager Audits with KMS/HSM Audits

Secret managers typically record secret reads; KMS/HSMs record key operations. Each source offers a distinct perspective:

- Secret manager audits show which principal fetched which secret or version.
- KMS audits show which key executed encrypt, decrypt, wrap, unwrap, sign, or verify.
- HSM audits may record sessions, roles, tokens, object handles, and operations per device capabilities.

With envelope encryption, an application may fetch a ciphertext/wrapped DEK from a secret store and ask the KMS to unwrap the DEK. Link secret store events with KMS operations using request IDs, workload identities, key IDs, timestamps, and trace context.

Never assume a single secret read always produces exactly one KMS event. Secret managers may cache plaintext or DEKs; operations may be batched; providers may use sessions or data key caches. Backend documentation and actual architecture dictate observability granularity.

## 15. Never Log Secret Values in Audit Logs

Audits must record the **access event**, not copy the accessed secret. If logs contain secret values, the logging system becomes a secondary secret store, usually searchable by far more people and tools than the original vault.

Never log:

- Passwords, passphrases, API tokens, or `Authorization` headers.
- Private keys, secret keys, DEKs, or decrypted plaintext.
- Request/response bodies containing credentials.
- PINs, recovery codes, refresh tokens, or session cookies.
- Environment dumps or full configurations containing secrets.

You can log:

- Principal ID and role.
- Secret resource ID and version.
- Operation, timestamp, and outcome.
- Policy decision, request ID, and approval reference.
- Sanitized workload, environment, and source context.

Redaction must happen before events leave the source process or enter the log pipeline. Masking only in search UIs is insufficient if raw events still store secrets in storage.

## 16. Protecting Audit Logs from Tampering

Audit logs carry evidentiary value. If a principal with secret access can also delete or alter logs, an attacker can hide their tracks.

Countermeasures:

- Ship audit events to a logging system isolated from source workloads.
- Use append-only or immutable/WORM storage per retention rules.
- Separate permissions to write logs, read logs, administer logs, and delete logs.
- Use a dedicated account/project/security domain for audit storage.
- Encrypt logs in transit and at rest.
- Synchronize clocks and monitor clock drift.
- Protect audit configurations against being disabled or narrowed in scope.
- Record changes to logging, retention, and destinations as distinct audit events.

Hash chains or event signatures can strengthen tamper detection, provided signing keys and anchors are managed independently. A hash chain cannot protect logs if an attacker controls both the log store and the signing key/anchor.

## 17. Controlling Access to Audit Logs

Not everyone needs to view every audit event. Logs can expose infrastructure topology, identities, employee activities, and sensitive resources.

Separate permissions:

| Permission | Typical Holders |
|---|---|
| Emit/write | Secret manager, KMS/HSM gateway, or authenticated collectors |
| Search/read | Security analysts, incident responders within scope |
| Configure | Security platform owners or audit administrators |
| Export | Personnel approved for investigations/compliance |
| Delete/retention override | Privileged role, dual control, and separate auditing |

Ordinary workloads must never delete audit events. Vault administrators should not inherently hold permissions to delete audit evidence. When exporting logs for investigations, protect exports and audit who accessed them.

## 18. Integrating with SIEM and Centralized Pipelines

Audit events from secret managers, IAM, KMS/HSM, cloud control planes, and workloads should flow into a centralized pipeline for normalization and analysis.

A typical pipeline:

~~~mermaid
flowchart LR
    A["Secret manager"] --> E["Collector / event bus"]
    B["IAM / identity provider"] --> E
    C["KMS / HSM"] --> E
    D["Cloud / workload audit"] --> E
    E --> F["Normalize + redact + validate"]
    F --> G["Immutable audit store"]
    F --> H["SIEM / detection rules"]
    H --> I["Alert / case management"]
    G --> J["Investigation / compliance evidence"]
~~~

The pipeline must authenticate senders, validate schemas, prevent event loss, handle duplicates, and preserve relative ordering where possible. Retain both source event IDs and ingest times to distinguish generation time from collector arrival time.

Do not rely on a single dashboard. Monitor pipeline health, event latency, dropped events, and collector configuration changes.

## 19. Detecting Anomalous Access

Signals useful for building detections:

- A workload reading secrets outside its normal resource list.
- A user or service account accessing production secrets from a development environment.
- A principal enumerating a large number of secrets in a short window.
- Repeated denied accesses across different paths or tenants.
- Secrets read from unfamiliar IPs, regions, clusters, or devices.
- Access occurring at hours or times inconsistent with workload schedules.
- A principal reading secrets right after receiving a new role.
- Unusual export, backup, or restore operations.
- Requests for an old secret or disabled version.
- Repeated rotation failures or rotations halted before completion.
- Changes to audit policies, log destinations, or retention immediately preceding sensitive reads.
- Human accounts bulk-reading secrets without an associated ticket or approval.

Never alert based on a single isolated attribute such as IP or time of day. Combine identity, workload, resource, policy changes, baselines, request volume, and legitimate change context to reduce false positives.

## 20. Example Detection Rule

Example logic detecting a workload reading many secrets beyond baseline:

~~~text
IF
  principal.type = "workload"
  AND count_distinct(resource.id) > allowed_secret_count
  AND time_window = 10 minutes
  AND NOT approved_rotation_or_restore_window
THEN
  alert = "unusual_secret_enumeration"
  severity = "high"
  include = [principal.id, resources, source, request_ids]
~~~

This is illustrative pseudocode, not a specific SIEM syntax. `allowed_secret_count` must be established from the workload's baseline. Rotation, backup, or deployment jobs may legitimately touch many secrets; tag change windows or assign dedicated workload identities to differentiate them.

Another rule can detect newly expanded privileges followed by secret reads:

1. A principal is granted a new role with permission to read production secrets.
2. Shortly afterward, the principal reads one or more sensitive secrets.
3. No corresponding approval or change request exists.
4. Generate an alert correlating the policy event and the secret access event.

## 21. Baselines by Workload and User

Baselines describe expected access behavior per principal:

- Which secrets/resources are read.
- Frequency and time windows.
- Environment, cluster, namespace, and region.
- Permitted operations.
- Which versions are normally used.
- Rotation, deployment, and backup schedules.

Baselines must not become permanent allowlists. When workloads change, update baselines via change management and review. Automatically learning all new behavior unchecked lets attackers gradually poison baselines.

For human access, baselines should factor in role, tickets, on-call schedules, approvals, and secret sensitivity. An administrator may hold break-glass access yet should not routinely read production secrets when duties do not require it.

## 22. Break-Glass and Emergency Access

Break-glass is an emergency access mechanism used when standard workflows cannot resolve an incident. It is a high-risk exception and must be tightly audited.

A sound workflow:

1. Requester authenticates with an individual identity and strong MFA.
2. States incident ID, justification, scope, and required duration.
3. System grants temporary access with minimal scope.
4. Where conditions permit, require dual approval or quorum.
5. Audit the request, approval, grant, secret reads, and revocation.
6. Automatically expire privileges after a short window.
7. Review all operations performed during the session.
8. Rotate secrets if exposure occurred during the emergency.

Never use shared admin accounts for break-glass. If emergency credentials must be stored offline, manage sealed secrets, inventory custodians, inspect periodically, and log every opening.

## 23. Periodic Access Reviews

Auditing does not serve post-incident investigation alone. Actual access data helps review whether existing permissions remain necessary.

During access reviews, examine:

- Which principals currently hold permission to read secrets?
- Which principals actually exercised those rights during the period?
- Are any roles or groups overly broad?
- Do secrets have clear owners?
- Do stale workloads or inactive service accounts still hold access?
- Does human access carry valid approvals and tickets?
- Are export, delete, rotate, and administer rights overly bundled?
- Do secrets/versions persist without active consumers?

Never treat "no access events" as sole proof that a permission is unnecessary. Logs may be incomplete or workloads may rely on caches. Combine inventory, dependencies, owners, and change plans before revoking rights.

## 24. Secret Access Auditing in Multi-Tenant Environments

In multi-tenant systems, audits must preserve tenant boundaries:

- Record verified tenant IDs or security boundaries.
- Bind principals to tenant/workload scopes.
- Prevent tenant A principals from enumerating tenant B resources.
- Log policy decisions and resource scopes at access time.
- Partition audit read permissions by tenant or restrict cross-tenant visibility to authorized security roles.
- Never place secret values or unnecessary customer data into events.

Even if a resource path includes a tenant ID, enforce backend authorization; never rely on callers passing the right path. Cross-tenant denied events are high-signal indicators and should trigger severity-appropriate alerts.

## 25. Time Synchronization and Event Correlation

Investigations must reconstruct event ordering across multiple systems. Clock drift can make it look like a policy changed after a secret read or an operation occurred before a token was issued.

Best practices:

- Record timestamps in UTC using a standard format.
- Retain both source event time and collector ingest time.
- Synchronize clocks via trusted sources and monitor clock drift.
- Propagate request IDs, trace IDs, session IDs, or correlation IDs whenever possible.
- Keep principal IDs, resource IDs, and key IDs/versions consistent across systems.
- Record source system and event schema version.

Do not join events solely by nearby timestamps. When correlation IDs are missing, combine multiple attributes and document the confidence level of the link.

## 26. Retention and Protection of Audit Data

Audit logs can contain identities, network addresses, work schedules, and operational details. Balance investigative capability against privacy and retention obligations.

Retention policies should define:

- Duration by event type and sensitivity.
- Legal, contractual, and compliance requirements.
- Legal/incident hold procedures.
- Secure deletion after retention expires.
- Access and export permissions during retention.
- Encryption in transit/at rest and management of log-protection keys.
- Ability to prove logs were not altered.

Do not keep all logs indefinitely merely because storage is cheap. Conversely, do not set retention so short that the organization cannot investigate late-discovered incidents. Base decisions on threat models and applicable requirements.

## 27. Protecting the Audit Pipeline Against Disabling

Attackers may attempt to disable auditing, redirect destinations, or flood event pipelines before accessing secrets. Monitor the audit infrastructure itself:

- Alert when audit logging is disabled or configured to drop event categories.
- Alert when collectors stop receiving events or event latency exceeds thresholds.
- Track dropped events, queue backlogs, and collector authentication failures.
- Record changes to destinations, retention, and access policies.
- Separate audit administration permissions from secret administration permissions.
- Maintain durable buffering/retries to prevent event loss during network disruptions.
- Periodically verify test events appear intact in the immutable store and SIEM.

If auditing cannot be written for a period, policies must decide whether sensitive secret operations may continue. High-criticality operations may require failing closed; high-availability systems require safe buffering and immediate alerts.

## 28. Incident Response When Anomalous Secret Access Is Detected

Upon receiving an alert, responders must verify and bound scope:

1. Identify principal, resource, version, operation, and outcome.
2. Check whether the identity/session is valid or shows signs of compromise.
3. Reconstruct the chain of policy changes, grants, secret reads, and KMS/HSM operations.
4. Inspect workload, host, deployment, source network, and request traces.
5. Determine whether the secret value may have been exposed or only requests were denied.
6. Isolate the principal/workload or revoke sessions as needed.
7. Rotate/revoke affected secrets and keys in dependency order.
8. Inspect downstream systems for evidence of credential usage.
9. Preserve audit evidence and prevent log alteration/deletion.
10. Document scope, timeline, decisions, and evidence.

If a private key was accessed without authorization, consider certificate revocation, key replacement, and affected data/signatures. If a service password was exposed, rotate at both the secret manager and target system, then confirm consumers switched to the new version.

## 29. Testing Audit Controls

Do not wait for an incident to learn whether auditing works. Build controlled test cases:

| Test | Expected Outcome |
|---|---|
| Authorized workload reads secret | Success event with accurate principal/resource/version |
| Unauthorized workload attempts read | Denied event with policy reason |
| Human enumerates many secrets | List/search events and policy-based alert |
| Policy modification | Before/after or policy version and actor logged |
| Secret rotation | Start/success/failure events and relevant versions logged |
| Disable/revoke | Event with actor, resource, approval, and outcome |
| Break-glass | Request, approval, grant, access, and revocation events |
| Audit destination modified | Separate event and independent alert |
| Collector stops receiving events | Health alert or event gap detected |
| Backup restore | Key/secret access and restore approval events |

Tests must use test secrets and test identities. Never simulate unauthorized production access to test detections without an approved change/incident simulation.

## 30. Implementation Example: Java Service Reading a Secret from a Vault

A Java service retrieves database credentials from a secret manager at startup. The design should:

1. Authenticate the workload using a short-lived workload identity.
2. Restrict secret manager policies to reading only the exact required secret path and version.
3. Have the secret manager emit an audit event with principal, resource, version, operation, and outcome.
4. Ensure the application never logs secret values; if database connection fails, log only the error code and request ID.
5. Have database audits record the principal/database role and connection outcome.
6. If the service calls KMS to unwrap a DEK, have KMS audits record key ID and operation.
7. Propagate correlation IDs connecting secret read, database connection, and KMS operations where supported by architecture.
8. Have security monitoring alert when workloads read out-of-scope secrets or abnormally many versions.
9. During rotation, create a new version, update the workload, and audit retirement of the old version.

Audits show which credential was issued to the workload; database audits show which credential or database identity was used to connect. Never log passwords in application logs to create that linkage.

## 31. Secret Access Auditing Design Checklist

Before enabling secret access auditing in production, confirm:

- [ ] Inventory exists for secrets, owners, purposes, environments, and classifications.
- [ ] Audit sources identified across secret manager, IAM, KMS/HSM, and workloads.
- [ ] Both control-plane and data-plane events are captured.
- [ ] Success, denied, failed, list, export, rotate, revoke, and destroy are logged.
- [ ] Principal IDs are stable and distinguish humans from workloads.
- [ ] Resource IDs and versions are logged without logging secret values.
- [ ] Events include UTC timestamp, operation, outcome, policy decision, and request ID.
- [ ] Approvals/tickets are linked to sensitive operations.
- [ ] Raw events are redacted before leaving the source; no tokens/passwords/key bytes logged.
- [ ] Audit store is isolated, append-only/immutable, and access-controlled.
- [ ] Changes to logging, retention, and destinations are also audited.
- [ ] Pipeline has health monitoring, loss prevention, and duplicate handling.
- [ ] SIEM includes detections for enumeration, denied bursts, role escalation, and anomalous access.
- [ ] Break-glass enforces MFA, narrow scope, expiration, approval, and full auditing.
- [ ] Periodic access reviews exist and remove stale principals.
- [ ] Retention aligns with legal, investigative, and privacy requirements.
- [ ] Tests cover allow, deny, policy change, rotation, revocation, restore, and audit outages.
- [ ] Incident response procedures exist to isolate principals, rotate secrets, and preserve evidence.

## 32. Checklist for Investigating Anomalous Access

When an alert fires, verify:

- [ ] Do the principal and session match their legitimate owner?
- [ ] Was the workload/host/deployment within a change window?
- [ ] Which secret resource and version were accessed?
- [ ] Was the request allowed, denied, or failed?
- [ ] Did a policy or role change recently?
- [ ] Does a valid approval/ticket exist?
- [ ] Are there corresponding KMS/HSM operations or downstream usages?
- [ ] Were there list/export operations or access across multiple tenants/resources?
- [ ] Could the secret value have been exposed, or only request metadata?
- [ ] Have sessions/identities been revoked and necessary secrets rotated?
- [ ] Is audit evidence preserved and the timeline reconstructed?

Secret access auditing turns secret access activity into inspectable, analyzable evidence. To make auditing valuable, accurately identify principals and resources, record both allows and denies, cover privilege changes and secret lifecycles, protect logs from tampering, and keep secret values out of the logging system itself. Combining audits from the secret manager, IAM, KMS/HSM, and workloads helps organizations detect anomalous access, conduct evidence-based investigations, and maintain least-privilege access.
