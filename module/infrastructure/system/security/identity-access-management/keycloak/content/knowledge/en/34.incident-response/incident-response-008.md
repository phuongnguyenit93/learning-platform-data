# Preserving Events, Configurations, and Change Audit Trails

## 1. Objectives of Evidence Preservation

During an identity incident, the operations team needs to answer questions such as: who modified the client, which privileges were added, which keys were used, which sessions may be affected, and whether changes occurred before or after containment.

If you only save an error screenshot, critical facts disappear as logs rotate, events expire, configurations are edited, or nodes are replaced. Conversely, uncontrolled collection can further expose tokens, credentials, and user data.

**Preservation** means keeping relevant data together with source context, timestamps, and handling provenance so it can be re-examined. It does not mean collecting every byte of data on the entire system.

After this lesson, learners will be able to:

- Identify critical evidence sources in systems using Keycloak.
- Capture current configurations before making changes and compare them against a baseline.
- Distinguish protected originals from redacted working/sharing copies.
- Create manifests, verify integrity, and record chain of custody.
- Reconstruct timelines from multiple sources of varying reliability.
- Explicitly document gaps and bounds on conclusions.

The content focuses on general IAM operations, independent of application programming languages or frameworks.

## 2. Prioritizing Between Preservation and Containment

An actively abused system must be contained. Do not delay necessary actions just to wait for a perfect evidence package.

However, many remediation actions destroy or alter important traces:

| Action | Traces That May Change or Be Lost |
|---|---|
| Terminating sessions | Active session state and related links |
| Deleting clients/providers/accounts | Configurations, permissions, and relationships needed for investigation |
| Rotating or removing keys | Active key details and pre-change trust state |
| Redeploying or replacing containers | Local logs, ephemeral state, and runtime information |
| Restoring a database | Post-restore-point data and change ordering |
| Changing logging settings | Subsequent log contents, format, and observability conditions |

When safe to do quickly, capture necessary state before making changes. If you must act immediately, record the operation, executor, timestamp, reason, and which data could not be captured in time.

Timelines should distinguish attacker changes, legitimate pre-incident changes, and response-team changes. An emergency admin command can also generate new audit events.

## 3. Scoping Collection

Start with an incident ID and working scope hypothesis:

```text
Incident: out-of-process modification of a client's redirect URI
Initial scope: partner realm, portal client, suspected timeframe
Questions: who changed it, what changed, which tokens/sessions may be affected?
Priority sources: admin events, client configuration, admin logs, and deployments
```

Then expand based on evidence. If the same admin account altered providers or roles, evaluate related objects; do not confine investigation to the first client simply because that is where the alert appeared.

Record:

- Realm, client, tenant, and environment.
- Running version, distribution, and artifact.
- Suspected timeframe along with uncertainty bounds.
- Questions each data source is expected to answer.
- Source owner and remaining retention window.
- Access restrictions, sensitivity, and estimated size.

Do not assume every source already holds historical data. Enabling admin events after discovery does not recreate events that were never stored.

## 4. Inventorying Evidence Sources

| Source | Information It Can Provide | Limitations to Remember |
|---|---|---|
| Keycloak user events | Logins, errors, and configured identity events | Only includes enabled event types still within retention |
| Admin events | Admin actions, resources, and admin context per config | Do not inherently contain full before/after state |
| Keycloak server logs | Errors, runtime processing, startup, and components | May be distributed per node, rotated, or lack detail |
| Configuration via Admin API/proper export | Configuration state at collection time | Not historical; some fields may be masked or omitted |
| Database and consistent backups | State and data stored at snapshot time | Requires proper procedures for a usable snapshot |
| Proxy/ingress/gateway | Requests, routes, statuses, and upstreams | May be unaware of internal IAM decisions |
| External IdP/LDAP | Authentications, account/group changes, or source admin actions | May itself be the compromised source or lack retention |
| Applications/APIs | Accepted tokens, permission decisions, and business actions | Do not automatically reflect all changes inside Keycloak |
| CI/CD, Git, and registries | Intended config, reviews, deployments, and images | Author/commit times do not prove who actually executed |
| Secret manager/KMS/HSM | Secret access, key versions, and management actions | Audit scope and granularity depend on service/config |

Do not treat a single source as the whole truth. A compromised admin account can still generate logs bearing a legitimate account name. A compromised host can have local logs deleted or tampered with.

## 5. Understanding User Events and Admin Events

User events focus on identity activities. Admin events focus on administrative operations. Stored event types, fields, storage location, and expiration policies must be verified on your exact version and configuration.

When collecting, also capture the event-recording configuration:

- Which event types are enabled?
- Are events stored, or only forwarded to external listeners?
- What are the expiration time and purge mechanism?
- Do admin events include representations?
- Which listeners or log destinations are active?

Without representations, an event may still show which resource was updated without revealing the full change content. With representations, data can be sensitive and still does not necessarily capture complete before/after state.

Do not use a single update admin event as a complete diff without verifying how the event is generated. Combine with snapshots, baselines, or other sources.

## 6. Capturing Current Configuration Before Modifying

A valuable configuration snapshot must be tied to a specific timestamp, source, and scope.

Commonly relevant configuration groups:

- Realms, session, token, and authentication policies.
- Clients, protocol types, redirect URIs, web origins, and logout URLs.
- Client scopes, protocol mappers, and claim contracts.
- Realm/client roles, composite roles, groups, and permission links.
- Identity Providers, LDAP providers, and corresponding mappers.
- Authentication flows, required actions, and credential policies.
- Admin configuration and relevant admin accounts/permissions.
- Public key metadata, key provider IDs, and usage status.
- Hostnames, proxies, public paths, and deployment config.
- Image digests, extensions, themes, and operational manifests.

Do not export private keys, passwords, or all environment variables into an ordinary working file just for a “complete snapshot.” Collect metadata and version references when sufficient for the question. If a secret truly must be preserved as evidence, it requires separate protection controls.

### 6.1. A Realm Export Is Not a Full-System Backup

A realm export must not be treated as a full backup of the database, sessions, events, external keys, extensions, and integration infrastructure. Contents depend on export method, access permissions, and version.

The Admin API may also return masked or partial data. Explicitly record the collection method and what it does not cover.

Do not re-import an export into the environment under investigation just to inspect the file. Recovery tests or deep analysis should use an appropriately isolated environment.

## 7. Maintaining Data Consistency and Limiting Source Changes

Prefer read-only methods with least-privilege permissions sufficient for the task. Log the collecting account/tool, since collection requests themselves may appear in audits or access logs.

For databases, use consistent snapshot/backup procedures supported by the DBMS and organization. Copying files actively being written or running disconnected queries at different timestamps may fail to reflect one coherent logical state.

For multi-node logs, collect across the right scope and account for overlapping time ranges. Retain instance/pod info, start/end timestamps, and node replacement events.

Do not directly edit databases, delete event records, or perform mass restarts merely to make sources “easier to collect.” If changes are required for response, separate them clearly as remediation actions and record them in the timeline.

Prioritize volatile data: logs about to rotate, expiring events, and relevant ephemeral state. Memory capture or ultra-sensitive data collection should be performed only with clear objectives, capability, and approved procedures; it is not mandatory for every incident.

## 8. Originals, Working Copies, and Shared Copies

Distinguish three artifact classes:

| Class | Purpose | Core Rule |
|---|---|---|
| Collected original | Preserve data exactly as collected | Strictly protect; restrict modification and access |
| Working copy | Analysis, normalization, or correlation | Link back to original and log transformations |
| Shared copy | Reporting, support, and coordination | Redact data appropriately for recipients |

A redacted file is no longer byte-identical to the original. It needs its own hash and metadata recording which original artifact it came from and by which process.

Never overwrite an original with a redacted copy. Conversely, never send an original containing credentials simply because a recipient needs to understand an error code. Often you can extract needed fields or build a sample request with placeholders.

Sensitive fields to check include tokens, cookies, authorization codes, passwords, bind secrets, private keys, user attributes, and tenant data. Base64, URL encoding, or archive compression do not make data non-sensitive.

## 9. Hashes and Preservation Manifests

Cryptographic hashes detect content modification after a reference value is generated. They do not prove who created the data, whether the source data was accurate, or whether it was tampered with before collection.

Example computing SHA-256 for a file in PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'X:\incident-042\originals\admin-events.json'
```

This is an illustrative path, not a command to run directly on the environment under investigation. Compute hashes only once the file is collected and finalized per procedure.

A manifest may describe:

```json
{
  "incident_ref": "incident-042",
  "artifact_ref": "artifact-007",
  "source_type": "keycloak-admin-events",
  "source_ref": "realm-test-01",
  "collected_at": "2026-11-30T08:30:00Z",
  "collection_method": "approved-read-only-export",
  "collector_ref": "responder-03",
  "time_range": {
    "from": "2026-11-30T06:00:00Z",
    "to": "2026-11-30T08:25:00Z"
  },
  "content_hash_algorithm": "SHA-256",
  "content_hash": "<actual-value>",
  "classification": "restricted",
  "limitations": ["<identified-gaps>"]
}
```

Do not treat a hash stored beside a file on the same compromised host as sufficient assurance. Anyone who can alter the file can alter both. Manifests and reference hashes must be protected via appropriate storage, access control, or independent verification.

If signing manifests, manage signing keys and trust separately. Signatures validate against the established key model; they do not turn an untrusted source into truth.

## 10. Recording Custody, Access, and Handoff Chains

To re-examine an artifact later, you must know who collected it, who received it, when, how, and whether it was transformed.

A minimal handoff record includes:

```text
Artifact reference
Sending and receiving individuals/groups
UTC timestamp
Purpose of access or handoff
Channel/repository used
Pre- and post-receipt hashes if applicable
Transformations performed
Notes on limitations or errors
```

Avoid relying solely on filenames. Filenames can change, or two files can share a name with different contents; artifact references and hashes disambiguate them.

Log read/extract activity as appropriate, restrict modification, and control exports. A folder labeled “investigation only” where everyone has write access does not guarantee originals remain intact.

Immutable storage or versioning can help, yet admin rights, retention, and actual delete/overwrite capabilities still must be verified.

## 11. Building Timelines with Time and Uncertainty

A single event can carry multiple timestamps:

- Time recorded inside a message/claim.
- Time the server processed and emitted the event.
- Time the proxy received the request.
- Time the collector ingested it.
- Time the investigator collected the artifact.

Do not treat them as identical. Collectors may ingest late due to queues; clocks across nodes may drift; claims inside a suspicious token may have been fabricated by the attacker.

When normalizing:

1. Preserve original timestamps and available timezone/precision.
2. Add a UTC field for alignment.
3. Document known clock skew and how it was determined.
4. Keep event time and ingestion time separate.
5. Record uncertainty intervals rather than inventing false precision.

Do not alter timestamps inside originals. When adjusting for analysis, work on working copies and record the conversion rule.

Example:

| Normalized Time | Observation | Source | Limitation |
|---|---|---|---|
| 08:10:02Z | Client updated | Admin event | No pre-change representation |
| 08:10:04Z | Admin request succeeded | Proxy | Identifies only observed account/connection |
| 08:12:00Z | Legitimate pipeline started | CI/CD | Must correlate artifact and review |
| 08:15:30Z | Token accepted by API | API | Claims do not prove human actor identity |

## 12. Change Trails Must Be Compared Against a Baseline

A current snapshot shows “what is.” To understand “what changed,” you need a trusted baseline or multiple snapshots over time.

Baseline sources may include reviewed configurations, verified deployment artifacts, confirmed backups, or controlled change records.

Notable IAM changes include:

- Added admin accounts or permissions.
- Added clients, enabled grants, or altered client authentication methods.
- Expanded redirect URIs/web origins.
- Modified mappers introducing new roles or claims.
- Altered high-privilege groups/composite roles or memberships.
- Added IdPs, LDAP providers, or modified account-linking rules.
- Altered authentication flows, MFA, or account-recovery mechanisms.
- Changed key providers, metadata, hostnames, or proxy trust.
- Disabled auditing, shortened retention, or altered log destinations.

Not every diff is malicious. Cross-check against approved changes, actors, deployment times, and actual impact.

Git history must also be interpreted accurately: client-supplied commit authors or timestamps do not by themselves prove who executed an action. Combine review trails, access permissions, pipelines, and actually deployed artifacts.

## 13. Correlating Multiple Sources to Assess Confidence

A correlation chain might look like:

```text
Admin event shows client resource was updated
        ↓
Snapshot shows current redirect URI
        ↓
Baseline shows previous URI
        ↓
Proxy shows admin request in the same timeframe
        ↓
CI/CD confirms presence or absence of corresponding deployment
        ↓
Application/API shows whether the change was actually used
```

Agreement strengthens conclusions, yet still distinguish:

- Account used vs. real human controlling the account.
- Request succeeded vs. full change took effect downstream.
- Token issued vs. token used.
- Log not found vs. action did not happen.

If logs are missing or show signs of tampering, state that explicitly. Independent sources like remote collectors, gateways, or deployment registries help cross-check, while still evaluating control and mutability of each source.

## 14. Protecting Evidence Data and Access Rights

Evidence stores can be more sensitive than ordinary logs because they concentrate configurations, identifiers, and access trails.

Define:

- Which groups may read originals, working copies, and shared copies.
- How data is encrypted and distributed.
- How access is audited.
- Retention duration and who authorizes disposal.
- How download/export rights are granted, managed, and revoked.
- How copies on workstations or support artifacts are handled.

Do not assume hashes or shortened names make data non-personal. A stable identifier can still correlate activity; sharing levels must match content and purpose.

Keep retention aligned with handling needs and organizational policy. If relevant data must be prevented from auto-deletion during investigation, coordinate authorized retention holds rather than altering system-wide retention without scope.

## 15. Common Mistakes

| Mistake | Consequence |
|---|---|
| Editing config first, capturing later | Loses baseline state needed for comparison |
| Taking only screenshots | Lacks structured data, provenance, and completeness |
| Assuming turning on auditing now gives history | Misses the gap before enabling |
| Overwriting originals with redacted copies | Loses ability to re-verify source data |
| Hashing files without protecting the manifest | Anyone able to alter data can alter both data and hash |
| Trusting timestamps from all sources equally | Produces incorrect event ordering |
| Treating realm export as full-system backup | Misses sessions, events, keys, or infrastructure outside export scope |
| Sending raw tokens/assertions for support | Creates an additional credential/data leak incident |
| Searching only for failed events | Misses successful unauthorized changes and accesses |
| Treating the account in audit as certain human actor | Overlooks compromised admin credentials or sessions |

## 16. Condensed Practical Workflow

1. Define incident ID, questions, and initial scope.
2. Identify volatile sources and remaining retention windows.
3. Record version, topology, clocks, and current audit configuration.
4. Collect necessary configurations/events using controlled methods.
5. Protect originals, generate hashes, and build manifests.
6. Record every containment action that alters sources.
7. Create normalized or redacted working copies as needed.
8. Reconcile baselines, multiple sources, and timelines.
9. Document conclusions with confidence levels, gaps, and unverified scope.
10. Audit final artifacts, access rights, and retention/handoff plans.

Do not expand collection indefinitely once evidence suffices to answer the questions. When new impact branches emerge, expand scope with justification following the same preservation principles.

## 17. Applied Exercise

An alert indicates a payment client has an unfamiliar redirect URI. Admin events are enabled without representation storage. Keycloak runs across multiple nodes; one node is about to be replaced by a pipeline. Proxy logs rotate daily, and configuration is partially managed in Git.

Build a plan answering:

1. Which sources must be preserved before the node is replaced?
2. Which configurations should be captured before removing the redirect URI?
3. What do representation-less admin events allow concluding, and what do they not?
4. Which baseline is trustworthy enough to identify the change?
5. How do you distinguish response-team actions from suspicious actions?
6. What information belongs in the manifest and custody chain?
7. Which sensitive data can be stripped from the shared evidence package while keeping it useful?

An appropriate plan preserves relevant logs prior to node replacement, captures current config and audit state, contains the change with timestamps, and reconciles admin events against baselines and pipelines. Conclusions must explicitly state the content history not stored by admin events rather than guessing it represents a full diff.

## 18. Key Principles to Remember

Useful evidence requires content, provenance, timestamps, and handling history. Hashes verify post-collection integrity; cross-referencing multiple sources evaluates what actually occurred.

Protect originals, analyze on working copies, share redacted copies, and state limitations explicitly. Sound preservation lets teams remediate incidents while retaining sufficient trails to verify root cause, scope, and response effectiveness.
