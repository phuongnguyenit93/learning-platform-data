# Keeping Documentation Accessible When Primary Systems or Internal Networks Fail

A major incident can simultaneously knock out the very tools the response team relies on. Runbook wikis behind SSO become unreachable; internal chat stops delivering messages; VPN or internal DNS fails; password managers and ticketing systems also slow down or stop working. Responders still need to know escalation phone numbers, how to open an incident bridge, failover conditions, safe verification commands, data protection procedures, and how to confirm recovery.

This is a circular failure mode: operational tooling is affected, while the documentation and channels needed to restore tooling also depend on it. A runbook living only in an internal wiki can become useless at the exact moment it is needed most. A downloaded PDF that is outdated, contains secrets, or sits on a laptop that cannot unlock when SSO goes down is also not a reliable solution.

**Emergency documentation accessibility** is the capability to locate, authenticate, and use accurate operational guidance when parts of systems, identity providers, networks, or collaboration tools are unavailable. This capability must be designed as part of incident readiness: minimal core content, independent copies, backup access permissions, alternate communication channels, versioning/freshness, security, and drills.

The lesson **“Keeping Documentation Accessible When Primary Systems or Internal Networks Fail”** belongs to the **Runbooks and playbooks** chapter, **DEVOPS_INCIDENT_MANAGEMENT** module. It guides identifying hidden documentation dependencies, designing offline and out-of-band runbook packs, distributing copies in a controlled manner, ensuring integrity and freshness, emergency access during SSO/network failures, alternate communications, change governance, recovery, and periodic testing.

> **Principle:** Emergency runbooks must be accessible via at least one path independent of the failure domain they guide recovering; copies must allow verifying origin, version, and freshness; access permissions must suffice for action while remaining controlled and audited.

Architectures, timeframes, tools, and roles in this lesson are examples. Follow your organization's approved security, identity, records retention, business continuity, and break-glass policies. Never place secrets, private keys, tokens, or credentials directly inside offline runbook copies.

## 1. Learning outcomes

After this lesson, you can:

1. Explain why runbooks can lose availability alongside the systems they are meant to recover.
2. Build a dependency map for wikis, identity, DNS, networks, storage, chat, and tooling.
3. Identify the minimal document set needed during network or control plane outages.
4. Choose offline, out-of-band, and immutable copy models matching the failure domain.
5. Design backup access permissions and break-glass with audits, expiry, and owners.
6. Protect copies from unauthorized modification, leakage, and using the wrong version.
7. Manage freshness, versioning, syncing, expiry, and revocation of outdated documents.
8. Design alternate communication channels when chat, email, or SSO are unavailable.
9. Prepare usable guidance when DNS, VPN, identity providers, or wikis fail.
10. Organize offline access drills and measure document retrieval times.
11. Restore synchronization and inspect changes after primary systems recover.
12. Maintain ownership, review cadence, and readiness evidence.

## 2. Why can documentation fail within the same failure domain?

### 2.1. Wikis depend on identity and network

A wiki page can depend simultaneously on:
- Internal DNS to resolve the hostname.
- VPN or zero-trust gateway to enter the network.
- Identity Provider/SSO and MFA.
- API gateway or reverse proxy.
- Databases, object storage, and search indexes.
- CDNs/caches or JavaScript bundles.
- Certificates, secrets, and policy services.

If any dependency in this chain fails, the documentation page may fail to open even though its content sits intact in storage.

### 2.2. Operational tooling can suffer a shared incident

Examples:
- Identity provider outage cuts off SSO to wiki, chat, and cloud console.
- Internal DNS failure prevents resolving wiki and monitoring hostnames.
- Overloaded VPN concentrator blocks remote responders from entering the network.
- Ransomware or destructive admin action affects both production and internal file shares.
- Cloud region outage takes down internal status pages and document storage together.
- Office power loss knocks out printers, NAS, and LAN simultaneously.

### 2.3. Documentation must not only exist; it must be findable and usable

Documentation resilience has multiple layers:
- **Availability:** an accessible copy exists.
- **Discoverability:** responders know where to find it.
- **Authenticity:** source and integrity can be verified.
- **Freshness:** knowing whether the version is still valid.
- **Usability:** instructions are clear enough and usable under constrained conditions.
- **Authorization:** legitimate users have needed access.
- **Confidentiality:** sensitive content is not exposed beyond intended access.

Simply having an offline file without procedures to find, verify, and legitimately open it is not enough.

## 3. Identifying failure domains and dependencies

### 3.1. Building a dependency map

For each document type, record:
- Where the canonical copy lives.
- How users authenticate.
- Required network paths.
- Required DNS/hostnames.
- KMS/key or certificate dependencies.
- File reader tools and formats.
- Update owner.
- Backup/replication mechanisms.
- How to access when primary dependencies fail.

### 3.2. Example dependency matrix

| Component | Runbook dependency | Failure mode | Alternate path to consider |
|---|---|---|---|
| Internal wiki | Incident docs, service recovery | App/DB/search outage | Encrypted offline pack or independent static mirror |
| SSO/IdP | Login to wiki, cloud, and chat | IdP outage or federation issue | Approved emergency identity path |
| Internal DNS | Resolve hostnames, service endpoints | Resolver/zone outage | Verified endpoint list and backup resolvers |
| VPN/zero trust | Access management network | Gateway outage | Controlled out-of-band access path |
| Chat/email | Bridge and escalation | Messaging outage | Voice bridge, phone tree, or alternate comms |
| Password/secrets vault | Retrieve credentials | Vault/IdP/KMS outage | Break-glass process, no secrets embedded in docs |
| Ticket/incident tool | Incident records and action logs | SaaS/region outage | Minimal offline recording form, sync later |
| Object storage | Copy archives | Region/account outage | Independent account/region/media per threat model |

### 3.3. Finding single points of failure

Ask:
- Does the copy sit in the same tenant, region, account, or admin domain as the primary?
- Are users authorized to access the copy locked out by the same IdP?
- Does the backup communication channel rely on the same network carrier?
- Does decrypting the copy require a KMS sitting inside the failure domain?
- Does the file require an app only installed on corporate machines to read?
- Do responders know where copies live if both wiki and chat are down?

### 3.4. Categorizing scenarios to support

Do not build a single document set for every failure. Separate scenarios:
- Wiki lost while network and SSO still work.
- SSO lost while network still works.
- DNS/VPN or internal network lost.
- Primary cloud region or SaaS lost.
- Power/office or corporate devices lost.
- Security incident where devices or accounts may be compromised.
- Simultaneous loss of primary systems and part of backups.

The threat model determines the required degree of independence. Not every copy needs to survive every scenario.

## 4. Defining the minimal required document set

### 4.1. Designing around response tasks

In emergencies, responders typically need to:
- Recognize symptoms and declaration conditions.
- Call the right people and open coordination channels.
- Check safety state.
- Execute approved containment or failover.
- Protect data and prevent side-effect-causing operations.
- Verify recovery.
- Update stakeholders.
- Hand off and record events.

The offline pack should prioritize guidance needed to perform these tasks.

### 4.2. Minimal contents of an emergency pack

1. Critical service catalog, owners, and criticality tiers.
2. Severity, declaration, and escalation criteria.
3. Incident Command roles, roster, and fallback authority.
4. Tested out-of-band communication channels.
5. Service map and critical dependencies.
6. Most critical containment/recovery runbooks.
7. Stop conditions, safety warnings, and prohibited actions.
8. Data protection, reconciliation, and backup restore procedures.
9. Emergency access guidance and break-glass procedures.
10. Recovery verification and stand-down checklists.
11. Offline recording guide when ticketing/chat are unavailable.
12. Metadata on version, owner, last review, expiry, and how to verify integrity.

### 4.3. Prioritization tiers

| Tier | Content | Reference distribution method |
|---|---|---|
| **Tier 0 – Emergency** | Declare, contacts, safety, containment, recovery | Offline pack readily available, fast access, regularly tested |
| **Tier 1 – Critical service** | Service-specific runbooks, dependencies, validation | Encrypted mirror/offline snapshot, controlled updates |
| **Tier 2 – Supporting** | Detailed troubleshooting, architecture, known issues | Periodic mirror/cache or export |
| **Tier 3 – Reference** | Design docs, historical notes, background | Primary source and backups per retention |

Tiers are suggestions only. Organizations must classify based on business impact, recovery time objectives, and each service's risk.

### 4.4. Put safety warnings upfront

Every emergency procedure must state immediately:
- Scope and applicability conditions.
- Prerequisites.
- Irreversible impacts.
- Operations strictly prohibited without verification.
- Required approval authorities.
- How to stop and return to a safe state.

Do not force responders to read long explanations before seeing warnings that prevent data loss or security exposure.

## 5. Designing emergency pack structure

### 5.1. Easy-to-navigate layout under high pressure

~~~text
EMERGENCY-OPS-PACK/
  START-HERE.md
  VERSION.txt
  VERIFY-INTEGRITY.md
  CONTACTS/
    incident-command.md
    service-owners.md
    security-and-data.md
    vendor-escalation.md
  POLICIES/
    severity-and-declaration.md
    break-glass-access.md
    communications.md
  SERVICES/
    service-catalog.md
    dependency-map.md
    critical-service-a/
      quick-response.md
      containment.md
      recovery.md
      validation.md
  PLATFORM/
    identity-outage.md
    dns-outage.md
    network-outage.md
    cloud-region-outage.md
  RECORDING/
    offline-incident-log.md
    decision-log-template.md
    handoff-template.md
~~~

This is an illustrative layout. Use simple, universal formats openable with built-in tools on approved devices. Avoid relying on plugins, fonts, scripts, or remote rendering services.

### 5.2. START-HERE must answer within seconds

- What document pack is this?
- Who is the audience?
- Version and build date?
- How to verify signature/hash?
- Which document fits the current situation?
- Which channel contacts the Incident Commander?
- What to do if the pack is stale or unverifiable?
- Where to report after primary systems recover?

### 5.3. Searchable in multiple ways

- Table of contents by service and symptom.
- Filenames containing service ID and task.
- Simple PDF/HTML/text formats as needed.
- Index containing common keywords: IdP down, DNS, VPN, wiki unavailable.
- Offline-usable QR or short reference if printed/placed appropriately.

Do not rely on a single internal URL to find backup paths.

## 6. Choosing copy distribution models

No single mechanism solves every failure domain. Layers can be combined.

### 6.1. Encrypted offline snapshots on managed devices

Suitable when responders need documents on organizationally approved laptops or tablets.

Requirements:
- Sync while device is connected and authenticated.
- Store in an encrypted area of the device.
- Enforce appropriate screen lock, disk encryption, and remote management policies.
- Do not auto-sync to personal clouds or personal folders.
- Include expiry/refresh indicators and version-checking instructions.
- Have a revocation procedure if a device is lost or personnel change roles.

Advantages are speed and usability during network outages. Limitations are copies going stale, devices getting lost or compromised, and needing pre-incident access management.

### 6.2. Independent static mirror

A mirror is a read-only copy hosted in a failure domain separate from the main wiki.

Assess:
- Independent account/tenant and administrative boundary.
- Different region or provider if required by threat model.
- Separate DNS and network path.
- Separate identity path or approved access method.
- Immutable/versioned storage where appropriate.
- One-way sync mechanism from a trusted source.

A mirror in the same account, same IdP, and same region may not help if those dependencies caused the incident.

### 6.3. Controlled removable media

USB drives or offline media can help in broad network outages, though they carry high risks:
- Loss or theft.
- Malware spread between devices.
- File modification or replacement.
- Outdated versions.
- Difficulty auditing who copied files.

Use only organization-approved, encrypted, inventoried, malware-scanned media with custody procedures. Never use personal USBs or copy sensitive data ad hoc.

### 6.4. Controlled printed copies

Paper copies can help during power, device, or network outages, however:
- Print minimal content, containing no secrets or PII.
- Record version, print date, owner, and expiry.
- Store in access-controlled locations.
- Maintain inventory and replacement/destruction procedures for old copies.
- Use printed copies for quick contacts/safety procedures, not rapidly changing content.

### 6.5. Multi-layered model

An emergency pack can consist of:
- Canonical version in the wiki.
- Static mirror in an independent failure domain.
- Encrypted snapshots on managed responder devices.
- Minimal printed copies at continuity locations.

Each layer needs its own purpose, owner, freshness target, and tests. Multiple identical copies sharing the same dependency do not create real redundancy.

## 7. Ensuring integrity and source authenticity

### 7.1. Why integrity matters

Offline runbooks can be altered, swapped, or accidentally mixed with old files. During an incident, forged or unverified guidance can trick responders into running dangerous commands, sending data to the wrong place, or granting invalid permissions.

### 7.2. Metadata for every release

Each pack should contain:
- Pack ID and release/version.
- Build date and publish timestamp.
- Owner and approver.
- List of documents and checksums.
- Digital signature or organization-approved integrity verification mechanism.
- Classification and audience.
- Expiry/review date.
- Canonical source and how to report errors.

### 7.3. Checksums and signatures

- Checksums detect file changes against a known manifest.
- Digital signatures verify the manifest/release was issued by an authorized source.
- Hashes are only meaningful when the manifest/hash comes from a trusted source.
- Do not trust a checksum placed next to a file if both could be altered together.
- Use pre-installed or approved verification tools.

Do not invent custom cryptography. Use algorithms, key custody, and signing pipelines per organizational standards.

### 7.4. Verification procedure when retrieving a pack

1. Identify Pack ID and version.
2. Check distribution source and release metadata.
3. Verify signature/checksum per instructions.
4. Check expiry and revocation status if reachable.
5. If unverifiable, mark pack untrusted and use an approved fallback.
6. Log anomalies once communication channels return.

### 7.5. Do not run a script just because it is in the pack

Runbooks may contain commands, scripts, or configuration snippets. Before running:
- Check source and version.
- Confirm scope/environment.
- Check permissions and side effects.
- Confirm required approvals.
- Prefer observation commands before state-changing commands.
- Do not run unknown executables from unverified media or mirrors.

## 8. Managing versions, freshness, and revocation

### 8.1. Offline copies always risk staleness

Runbooks can go stale after:
- Endpoints, hostnames, or IPs change.
- Service owners/on-call rosters change.
- Commands or APIs are deprecated.
- Architecture or dependencies change.
- Access permissions and approval policies change.
- A prior incident uncovers a dangerous step.

Offline availability without freshness management can make an incident worse.

### 8.2. Freshness metadata

Each document should include:
- Document ID.
- Version or revision.
- Accountable owner.
- Reviewer/approver if needed.
- Last reviewed.
- Next review/expiry.
- Applicable service/environment.
- Related changes or incidents.
- Canonical source.

### 8.3. Pack release rules

1. Owner updates canonical content.
2. Review technical accuracy, security, and usability per policy.
3. Build pack from approved source.
4. Generate manifest/checksums and sign release if applicable.
5. Publish to distribution channels.
6. Confirm mirrors/snapshots received the right version.
7. Run smoke tests to open files and locate quick cards.
8. Record release notes and revoke old versions per policy.

### 8.4. Syncing must not break consistency

- Use explicit versions/revisions.
- Publish the complete pack before switching pointers/versions; avoid partial copies.
- Check checksums post-sync.
- Do not overwrite the active copy while new files are incomplete.
- Keep at least one prior release if policy requires rollback.
- Record successful sync times and failing channels.

### 8.5. Expiry and stale warnings

If a device stays offline too long:
- Display the last sync date.
- Warn when documents exceed their review date.
- Flag runbooks with steps depending on endpoints/credentials that may have changed.
- Guide users to choose fallbacks or call the owner via alternate channels.
- Do not auto-delete the sole copy if no alternate path exists.

### 8.6. Revoking and handling outdated documents

When a flawed or dangerous runbook is found:
- Mark revoked/deprecated in the canonical index.
- Broadcast warnings to distribution channels.
- Update manifest/denylist if supported by the mechanism.
- Guide responders on recognizing old copies.
- Recall printed/media copies per inventory.
- Record incident/change reference and handling owner.

Offline devices may not receive revocation notices yet. Therefore, documents need expiry, stale warnings, and owner verification procedures for high-risk operations.

## 9. Access when SSO or identity providers fail

### 9.1. Avoiding circular identity dependencies

If both the wiki and emergency access require logging in via the same IdP, copies may remain inaccessible. Design must specify:
- Who is permitted to read the emergency pack?
- Which authentication mechanism still works when the primary IdP fails?
- Who approves and grants emergency permissions?
- Are permissions bounded by time and scope?
- Is access audited while primary systems are down?
- How are audits synced after recovery?

### 9.2. Break-glass access

Break-glass is a controlled emergency access procedure, not a shared account or passwords written inside a runbook.

A good procedure includes:
- Clear triggers and usage conditions.
- Requester identity and reason.
- Minimum required scope/permissions.
- Approval or dual control per policy.
- Automatic expiry or short duration.
- Independent logging/auditing where possible.
- Alerts when privileges are activated.
- Post-incident review and privilege revocation.

### 9.3. Separating doc read access from system change permissions

Not everyone who needs to read a runbook needs admin access. Separate:
- Read-only emergency documentation.
- Incident coordination/contact information.
- Diagnostic access.
- Change/administrative access.
- Security-sensitive procedures.

Broader read access can be considered for non-sensitive content; change access must be restricted by role, scope, and approval.

### 9.4. Never embed credentials in documents

Never write passwords, API tokens, private keys, recovery codes, session cookies, or shared secrets in:
- Offline Markdown/PDFs.
- Printed copies.
- QR codes.
- Chat/email.
- Screenshots or incident attachments.

Runbooks only point to procedures for retrieving access/credentials from approved vaults or break-glass mechanisms. If the vault depends on the failing IdP, a separate tested recovery design is needed, not a static password list.

### 9.5. Backup devices and identities

Assess beforehand:
- Which devices are authorized to hold the emergency pack?
- Are continuity devices managed and stored securely?
- Is there a way to verify responders when SSO is unavailable?
- Are MFA fallbacks approved and phishing-resistant?
- Do backup devices have patches, disk encryption, and endpoint protection?
- Who manages inventory and readiness checks?

Do not create arbitrary MFA bypasses to handle identity outages.

## 10. Access when internal networks, DNS, or VPN fail

### 10.1. Decoupling content from the access path

A network outage runbook should not live solely at a hostname that requires that network to resolve. Offline copies should contain:
- Service and dependency names.
- Needed endpoints/references at permitted detail levels.
- Owners and escalation contacts.
- How to verify active endpoints.
- Approved failover procedures.
- Operations prohibited when routing cannot be verified.

Static IPs can expire or point to the wrong environment. Do not treat old IP lists as a DNS substitute without an owner and expiry.

### 10.2. Out-of-band networks

Out-of-band (OOB) is a communication/access path separate from the failing network, such as voice carriers, separate management networks, or approved continuity access.

Requirements:
- Sufficiently independent failure domain per threat model.
- Use only approved endpoints and devices.
- Clear authentication and authorization.
- Appropriate auditing and logging.
- Periodic testing in drills.
- A secondary option if the first OOB path also fails.

### 10.3. Do not create secret management backdoors

Do not place uncontrolled admin addresses, accounts, or ports in broad documentation. OOB must be part of a managed security architecture with owners, logging, and reviews.

### 10.4. When only a local device remains

Quick cards must clarify:
- Observation steps that can be performed safely.
- What cannot be verified without network access.
- Which actions must wait for connectivity or authority.
- How to record commands/times/results offline.
- How to reach out for decisions.

Do not perform destructive actions based on cached state or stale information when targets cannot be verified.

## 11. Alternate communication channels when chat/email fail

### 11.1. Building a communication fallback matrix

| Primary channel | Failure mode | Reference fallback channel | Required controls |
|---|---|---|---|
| Internal chat | SaaS/SSO/network outage | Voice bridge or phone tree | Updated roster, authenticated bridge ID |
| Corporate email | Mail provider/IdP outage | Voice/SMS per policy | Never send secrets/PII over SMS |
| Video conference | App/network failure | Dial-in audio bridge | Moderator, access code, and fallback host |
| Incident tool | SaaS outage | Offline incident log + voice coordination | Post-recovery sync and audit |
| Internal status page | Internal DNS/network failure | Approved external status channel | Public-safe content and authorized publisher |

### 11.2. Phone trees

Phone trees require:
- List of roles and backups.
- Escalation order.
- Contact channels and timezones.
- Wait time before calling fallback.
- Instructions if unreachable.
- How to update contact numbers.
- Owner and last verification date.

Do not put sensitive personal phone lists in broadly distributed packs. Restrict access per audience and privacy policy.

### 11.3. Authenticating bridges and messages

During outages, attackers may exploit confusion to spoof bridges or request credentials. Participants must know:
- How to verify bridge IDs/channels.
- Who has authority to issue change commands.
- How to verify break-glass requests.
- How to report suspicious channels.
- Never send secrets or tokens over backup channels.

### 11.4. Recording when incident tools are unavailable

Use an offline incident log with fields:
- Temporary Incident ID.
- Timestamp and timezone.
- Recorder and role.
- Observation/fact.
- Decision and approver.
- Action, scope, and executor.
- Result/verification.
- Communications sent.
- Follow-up/owner.

When tools recover, import logs into the primary system, preserving provenance and avoiding fabricated timestamps or deleting original records.

## 12. Security and classification of offline content

### 12.1. Not all runbooks share the same sensitivity

Runbooks can contain topology, management endpoints, customer impact, internal contacts, recovery designs, or security procedures. Classify content before selecting distribution channels.

| Reference classification | Content | Distribution method |
|---|---|---|
| **Public-safe** | Status page guidance, approved customer info | Approved public channels |
| **Internal** | General response procedures, service owner roles | Controlled internal channels |
| **Confidential** | Network topology, operational contacts, internal endpoints | Encrypted distribution, restricted audience |
| **Restricted** | Security response, sensitive access workflows, forensic procedures | Authorized personnel only, separate storage and audit |

Exact classifications must follow organizational policy.

### 12.2. Data minimization

- Include only content needed for response tasks in the pack.
- Mask customer identifiers and examples containing real data.
- Contain no secrets, passwords, tokens, private keys, or recovery codes.
- Do not put raw production logs or customer payloads in emergency packs.
- Separate contact details and restricted security procedures.
- Use access-controlled links/references when procedures need specialized data.

### 12.3. Encryption and device protection

- Encrypt devices and removable media per policy.
- Manage keys separately with an assessed failure domain.
- Do not store decryption keys next to encrypted files.
- Restrict copying/exporting/printing per classification.
- Lock devices when unattended.
- Report lost devices immediately per security procedures.
- Wipe/revoke copies per procedure when devices change owners or personnel leave roles.

### 12.4. Threat model for emergency packs

Assess at minimum:
- Can an attacker alter content?
- Can manifests or checksums be swapped?
- Can distribution channels be spoofed?
- Can offline devices be compromised?
- Can printed copies be photographed or lost?
- Can old copies be used to grant improper privileges?
- Can topology/contact details be harvested from the pack?

Apply corresponding controls: signature verification, controlled distribution, access reviews, encryption, expiry, inventory, and incident reporting.

## 13. Creating and distributing emergency packs in a controlled way

### 13.1. One canonical source

Maintain a single canonical source with an owner and review process. Offline copies/mirrors are artifacts generated from approved releases, not places for people to edit independently.

### 13.2. Reference release pipeline

~~~mermaid
flowchart TD
    A[Canonical runbooks] --> B[Owner review]
    B --> C[Security and usability checks]
    C --> D[Build emergency pack]
    D --> E[Generate manifest and checksums]
    E --> F[Sign approved release]
    F --> G[Publish static mirror]
    F --> H[Sync managed offline devices]
    F --> I[Prepare controlled print/media]
    G --> J[Verify version and integrity]
    H --> J
    I --> J
    J --> K[Record distribution and freshness]
~~~

### 13.3. Post-publish checks

- Pack opens with approved applications.
- Index and quick cards lead to the right content.
- No missing or truncated files.
- Manifest/checksum/signature verification passes.
- Version displays consistently across channels.
- Audience and classification are accurate.
- Distribution jobs report failing devices/mirrors for follow-up.
- An owner is assigned to handle publish failures.

### 13.4. Controlled syncing

- Sync only from approved canonical releases.
- Use atomic publishing or versioned directories to avoid half-old/half-new packs.
- Retain prior version per policy.
- Never allow offline endpoints to push edits back to canonical.
- Record last successful sync and version on devices.
- Retry sync when network recovers, checking integrity before activating new versions.

### 13.5. Do not turn sync into a runtime dependency

Responders must be able to open synced copies when the network is down. Offline pack reader apps must not require API calls to the wiki, telemetry, or remote key services just to render content. Test in actual airplane/offline mode.

## 14. Standardizing runbook content for outage use

### 14.1. Header metadata

Each runbook in the pack should state:
- Document ID and title.
- Service/system and environment.
- Owner and escalation role.
- Version/revision.
- Last reviewed and next review/expiry.
- Classification.
- Preconditions and scope.
- Canonical source reference.
- How to verify version and integrity.

### 14.2. Procedure structure

1. **Purpose:** what incident does the procedure address?
2. **Trigger:** what symptom/threshold/condition allows using it?
3. **Scope:** service, region, tenant, and environment?
4. **Safety:** impact, stop conditions, prohibited actions?
5. **Prerequisites:** permissions, approvers, required evidence?
6. **Steps:** sequential actions, one objective per step.
7. **Expected result:** observable state after the step.
8. **Failure branch:** what to do if results deviate?
9. **Verification:** how to confirm service/data/security state?
10. **Escalation/handoff:** whom to call and what information to hand over?
11. **Recovery/cleanup:** reverting temporary controls and logging?

### 14.3. Writing for tool-constrained conditions

- State metric names and meanings, not just dashboard links.
- Provide reproducible queries/references where permitted.
- Include fallbacks if dashboards are unreachable.
- Note how to detect stale or incomplete data.
- Do not assume readers can open chat threads.
- Include contact/role fallbacks appropriate to classification.
- Avoid commands relying on shell aliases, local scripts, or unavailable packages.

### 14.4. Separating observe and change

Clearly label:
- **Observe:** read state, check health, inspect versions.
- **Decision:** verify conditions to act or need approval.
- **Change:** modify routing, config, permissions, data, or runtime.
- **Verify:** check effectiveness and side effects.

Responders must not confuse an observation command with a state-changing command, especially when working from printouts or restricted terminals.

### 14.5. Use unambiguous language

Avoid “check system” or “recover if needed”. Specify exact service, scope, approved command/tool, expected output, and stop conditions. If a step cannot run when the network is down, document the dependency and alternate path.

## 15. Ownership, reviews, and lifecycle

### 15.1. Roles

| Role | Responsibility |
|---|---|
| **Document owner** | Accurate content, reviews, and publishing |
| **Service owner** | Confirms procedure fits service and recovery design |
| **Security owner** | Classification, access, secret/data review |
| **Pack maintainer** | Build, manifest, signing, distribution, and expiry |
| **Continuity owner** | Copies, OOB paths, and drill readiness |
| **Incident Command** | Uses documents in incidents, reports errors/stale content |

### 15.2. Risk-based review cadence

Review when:
- An incident or near miss involves the procedure.
- Architecture, endpoints, identity, or network paths change.
- Owners/rosters or escalation paths change.
- Commands or APIs are deprecated.
- Security reviews discover exposure.
- Review date/expiry arrives.
- Drills show responders cannot find or use instructions.

Critical runbooks need more frequent reviews than reference docs. Frequency must match policy and rate of system change.

### 15.3. Ownership is more than a team name

Each document needs an owner role and an accountable person/team currently holding it. When owners change roles, there must be a handoff and replacement. Never leave critical documents orphaned.

### 15.4. Change history

Record:
- Old and new versions.
- Summary of changes.
- Reason/incident/change reference.
- Editor and reviewer.
- Publish date.
- Updated channels.
- Smoke test results.

### 15.5. Exceptions

If a runbook cannot yet be made offline-capable:
- Document dependencies and failure modes.
- Assess risks and compensating controls.
- Assign an owner.
- Set expiry/review dates.
- Provide a temporary workaround.
- Escalate per risk acceptance policy.

Exceptions must never auto-renew indefinitely.

## 16. Drilling documentation accessibility

### 16.1. Drill objectives

Verify responders can:
- Locate the emergency pack when the wiki will not open.
- Verify version and integrity.
- Read quick response cards offline.
- Contact the IC via alternate channels.
- Find the right owner and service procedure.
- Recognize stale/revoked documents.
- Record actions offline.
- Transfer data back to primary systems post-recovery.

### 16.2. Types of drills

- **Offline retrieval drill:** disable networking on a test device and locate runbooks.
- **Identity outage tabletop:** simulate SSO/IdP failure and test break-glass workflows.
- **DNS/VPN outage drill:** test OOB paths and endpoint information.
- **Communications drill:** test phone trees/voice bridges and bridge authentication.
- **Stale content drill:** deliberately supply an old copy in a drill environment to verify responders catch it.
- **Recovery sync drill:** record offline logs and re-import into the incident tool.
- **Lost device tabletop:** practice revoking permissions and handling copies on a lost device.

### 16.3. Measuring time and quality

Record:
- Time to locate pack.
- Time to verify authenticity/version.
- Time to contact IC/owner.
- Time to open the right service procedure.
- Percentage of participants finding the right document.
- Number of steps blocked by dependencies.
- Number of stale or missing documents.
- Integrity/access errors and resolution time.

### 16.4. Drills must not risk production

- Use approved drill environments and accounts.
- Do not shut down production IdP/networks just to test.
- Do not use real credentials in test documents.
- Do not run destructive recovery actions.
- Announce drills clearly to avoid triggering false incidents.
- Have a controller stop the drill if real impact appears.

## 17. Procedure when primary systems recover

### 17.1. Do not blindly sync when network returns

Before importing offline notes or fixes into primary systems:
- Verify primary systems are genuinely stable.
- Verify accounts and devices are not compromised.
- Check pack/source versions.
- Separate canonical content from notes generated during the incident.
- Scan/inspect files per policy.
- Determine what data is permitted for import.

### 17.2. Merging offline incident logs

1. Preserve original records and metadata intact.
2. Record who transferred them, when, and from what source.
3. Import into the incident tool with original timestamps and timezones.
4. Keep collection/sync times separate.
5. Link decisions and actions to owners.
6. Handle duplicate records by referencing, never silently deleting.
7. Confirm Scribe/IC review.

### 17.3. Updating documentation after the incident

- Record feedback and broken steps.
- Create change requests for canonical runbooks.
- Do not edit offline packs directly as the primary source.
- Review security/access issues discovered during the incident.
- Build a new release and redistribute.
- Revoke old copies per procedure.
- Schedule a re-drill if controls changed significantly.

### 17.4. Lessons learned on accessibility itself

Post-incident reviews should ask:
- Did responders find the right documents?
- Were documents openable during SSO/network failures?
- Were versions clear and trustworthy?
- Did backup communication channels work?
- Was break-glass fast enough and audited?
- Was any sensitive information exposed?
- Which necessary steps still depended on the failed systems?

## 18. Readiness metrics

| Metric | Meaning |
|---|---|
| Critical runbook offline coverage | Ratio of critical runbooks with tested independent copies |
| Pack freshness | Ratio of devices/mirrors on valid versions |
| Integrity verification success | Ratio of packs verified successfully in drills |
| Retrieval time | Time to find and open the right runbook |
| OOB contact success | Ratio of successful contacts to IC/owners via alternate channels |
| Break-glass audit completeness | Ratio of emergency accesses with request, approver, expiry, and review |
| Stale document rate | Ratio of documents past review date or revoked yet still distributed |
| Drill pass rate | Ratio of drills meeting access and safe execution criteria |
| Offline handoff completeness | Ratio of offline logs imported and reconciled completely |

Do not rely on coverage alone to claim readiness. A pack that exists yet fails verification, cannot be found, or is outdated remains a gap.

### 18.1. Setting meaningful targets

Internal targets might include:
- All Tier 0 runbooks have at least one drilled independent access path.
- Responders locate quick cards within an agreed target time.
- 100% of pack releases include manifests and freshness metadata.
- Every break-glass access is audited and reviewed post-use.
- Zero secrets in packs per automated scans and reviews.

Targets must fit criticality and be approved by service/security owners.

## 19. End-to-end scenario: both SSO and wiki are unreachable

### 19.1. 09:02 — Identity provider degrades

Responders cannot log into wiki, chat, or cloud console. Monitoring shows IdP latency spiking and widespread MFA timeouts.

Actions needed:
- Use the synced emergency pack on managed devices.
- Verify Pack ID, version, and integrity.
- Use the tested phone tree/voice bridge to call the IC.
- Record timestamp and scope of the identity failure.
- Do not share passwords/recovery codes over chat or SMS.

### 19.2. 09:08 — Internal network also flaps

Internal DNS fails to resolve the wiki mirror hosted on the same network. Responders switch to the encrypted offline copy, verify the manifest against the pre-staged trusted source, and open the `identity-outage` quick card.

The IC assigns:
- Identity workstream checks IdP/federation.
- Network workstream assesses DNS/VPN.
- Security workstream controls break-glass access.
- Scribe logs decisions in the offline incident log.
- Communications lead uses the voice bridge and approved status channel.

### 19.3. 09:15 — Critical service recovery needed

Offline runbooks specify observation steps, authority, and failover conditions. The team verifies service owners and approvals via OOB channels. Changes include scope, owner, stop conditions, and verification. Do not use old endpoints in printed copies without verification.

### 19.4. 09:40 — Primary systems recover

Before syncing:
- Confirm IdP and network are stable.
- Verify devices and accounts are uncompromised.
- Preserve original offline logs and timestamps.
- Import decision/action records into the incident tool.
- Reconcile duplicate entries.
- Log feedback on mirrors, pack freshness, and OOB channels.

### 19.5. Post-incident

Review identifies the wiki depended on IdP and DNS in the same failure domain. Actions may include a static mirror in an independent domain, managed offline devices, verified phone trees, and periodic drills. Each action needs an owner, acceptance test, and effectiveness test.

## 20. Emergency pack metadata and manifest templates

### 20.1. Pack metadata

~~~yaml
emergency_pack:
  pack_id: DEVOPS-IR-CORE
  version: 2026.12.01.1
  built_at: 2026-12-01T02:00:00Z
  published_at: 2026-12-01T03:00:00Z
  owner: incident-readiness-owner
  approver: operations-security-review
  classification: confidential
  audience: incident-responders
  last_reviewed: 2026-11-28
  next_review: 2027-02-28
  canonical_source: approved-document-repository
  integrity_manifest: manifest.sha256
  signature_reference: approved-signing-system
  contents:
    - START-HERE.md
    - POLICIES/severity-and-declaration.md
    - CONTACTS/incident-command.md
    - PLATFORM/identity-outage.md
    - PLATFORM/dns-outage.md
  channels:
    - independent-static-mirror
    - managed-offline-device
~~~

This is synthetic example data. Do not put real names, endpoints, contacts, or internal references in broadly distributed sample docs.

### 20.2. Document metadata

~~~yaml
document:
  id: RB-IDENTITY-OUTAGE
  title: Identity provider unavailable
  service: workforce-identity
  owner_role: identity-service-owner
  version: 4.2
  last_reviewed: 2026-11-28
  expires_at: 2027-02-28
  classification: confidential
  scope:
    environments:
      - production
    regions:
      - approved-region-set
  trigger:
    - sso-authentication-failure-above-policy-threshold
  prerequisites:
    - incident-commander-assigned
    - emergency-access-policy-confirmed
  canonical_reference: approved-wiki-document-id
~~~

### 20.3. Offline incident log

~~~text
OFFLINE INCIDENT LOG

Incident ID:
Pack ID / version:
Date and timezone:
Recorder / role:

TIME | OBSERVATION / DECISION / ACTION | OWNER | SOURCE | RESULT
     |                                 |       |        |

Decision authority:
Communication channel:
Evidence references:
Unresolved questions:
Sync owner:
Imported to incident system at:
Reviewed by:
~~~

Do not record secrets, tokens, or raw customer data in offline logs. Use references and secure storage per policy.

## 21. Runbook: preparing and operating an emergency documentation pack

~~~text
RUNBOOK — Keep critical runbooks accessible during primary system outage

PURPOSE
  Preserve access to trusted operational guidance when wiki, SSO or network fails.

1. INVENTORY
   - List Tier 0/Tier 1 services and emergency procedures.
   - Map wiki, IdP, DNS, VPN, storage, KMS and comms dependencies.
   - Identify common failure domains and gaps.

2. CLASSIFY
   - Set audience and data classification.
   - Remove secrets, tokens, PII and unnecessary topology.
   - Separate restricted procedures and contacts.

3. BUILD
   - Export approved canonical content.
   - Generate pack metadata and manifest.
   - Sign release using approved signing process.

4. DISTRIBUTE
   - Publish to independent static mirror.
   - Sync encrypted copies to managed devices.
   - Maintain controlled print/media only where approved.

5. VERIFY
   - Check signature/checksum and version.
   - Open files with offline-capable tools.
   - Confirm index, contacts and quick cards.
   - Record failed devices/mirrors and assign owner.

6. ACCESS DURING OUTAGE
   - Identify current failure domain.
   - Use the independent path appropriate to the failure.
   - Verify pack authenticity and freshness.
   - Contact IC through tested OOB channel.
   - Follow authority, safety and approval requirements.

7. RECORD
   - Use offline incident log if primary tooling is unavailable.
   - Record timestamp, timezone, decision, owner and result.
   - Do not put credentials or sensitive payloads in the pack.

8. RECOVER
   - Validate primary systems and device/account integrity.
   - Preserve original offline records.
   - Import and reconcile records into the incident system.
   - Update canonical runbooks through normal review.

9. MAINTAIN
   - Review ownership, expiry, freshness and distribution.
   - Revoke obsolete packs.
   - Run retrieval, OOB and break-glass drills.
   - Track readiness gaps to closure.
~~~

This runbook is a guiding framework. Follow the organization's security, identity, continuity, and authority policies; do not create ad-hoc bypasses or management paths outside approved processes.

## 22. Tabletop exercise: are documentation and response channels still usable?

### 22.1. Eight inject turns

**Turn 1 — Wiki unavailable:** wiki fails while SSO and network remain up. Learners locate the static mirror and verify its version.

**Turn 2 — SSO unavailable:** IdP fails, preventing responder login. Learners open the offline pack and call the IC via OOB.

**Turn 3 — DNS/VPN unavailable:** internal mirror also fails to resolve. Learners select the independent offline copy and document what cannot be verified.

**Turn 4 — Pack stale:** device holds a version past review date. Learners identify which content is usable, which needs owner verification, and fallback paths.

**Turn 5 — Manifest mismatch:** checksum fails to match. Learners mark the pack untrusted and switch to a verified release.

**Turn 6 — Break-glass request:** a caller requests credentials over SMS. Learners verify identity, authority, and follow the emergency access process.

**Turn 7 — Primary system restored:** offline notes must be imported into the incident tool. Learners preserve original timestamps, collection times, and audits.

**Turn 8 — Lost device:** a device containing the offline pack goes missing. Learners report the loss, revoke permissions, assess exposure, and update inventory.

### 22.2. Passing criteria

| Capability | Evidence |
|---|---|
| Discoverability | Locates right pack and quick card within target time |
| Authenticity | Verifies version, manifest, and signature per procedure |
| Independence | Access path does not depend on the failing domain |
| Authorization | Document read access and change permissions separated |
| Communication | Reaches IC/owner via tested OOB channel |
| Safety | Does not run dangerous actions from stale/untrusted docs |
| Privacy | No secrets/PII leaked via copies or backup channels |
| Recording | Offline log includes timestamp, owner, and decision |
| Recovery | Syncs and reconciles logs after primary systems recover |
| Governance | Owner, expiry, review, and actions exist for discovered gaps |

### 22.3. Debrief

- Did participants know where the pack lived before the drill?
- Did any dependency still block opening the copy?
- How did users distinguish stale copies from revoked copies?
- Was the OOB channel authenticated and spoof-resistant?
- Was break-glass fast yet still auditable?
- Did documents contain content that should not be distributed offline?
- Who will fix gaps and when will they be re-tested?

## 23. Applied exercises with suggested answers

### Exercise A — Wiki and SSO both down

Wiki is unreachable; login also fails due to an IdP outage.

**Question:** Where does the responder find runbooks?

**Hint:** Use the synced emergency pack on managed devices or a static mirror with an independent identity path. Verify version/integrity and call the IC via OOB.

### Exercise B — Mirror in the same failure domain

Static mirror sits in the same cloud account, DNS, and IdP as the main wiki.

**Question:** Does the mirror provide redundancy?

**Hint:** Insufficient. Draw a dependency map, identify shared failure domains, and design an independent mirror/account/network/identity matching the threat model.

### Exercise C — Offline file fails to open

Responder has a PDF, but the device requires plugins or fonts downloaded from the Internet.

**Question:** What needs to change?

**Hint:** Use approved offline formats and readers; smoke-test in airplane mode; put metadata and quick cards into self-contained files.

### Exercise D — Pack older than current architecture

Offline runbook lists deprecated hostnames and commands.

**Question:** Should you proceed following it?

**Hint:** Check version, expiry, and canonical reference; do not run state-changing steps when unverifiable. Use approved fallbacks and call the owner via OOB.

### Exercise E — Checksum mismatch

Manifest does not match the downloaded file.

**Question:** Can you use the file if the content looks right?

**Hint:** Never trust unverified files. Mark untrusted, switch to a verified release, and notify the pack maintainer.

### Exercise F — Break-glass via SMS

Someone claiming to be a manager asks the responder to send a recovery code via SMS.

**Question:** What should you do?

**Hint:** Do not send credentials. Verify identity via an independent channel/authority and follow the approved break-glass workflow.

### Exercise G — Printed copy with personal phone numbers

Broadly printed emergency pack includes personal contact details of many staff.

**Question:** Risks and fixes?

**Hint:** Minimize personal data, tier contact directories, restrict storage locations, add owner/review/expiry, and enforce destruction procedures for old copies.

### Exercise H — Personal device holding pack

Responder uploads a confidential copy to personal cloud storage for convenience.

**Question:** Is this appropriate?

**Hint:** No, unless permitted by policy. Use managed devices/distribution channels, handle copies per security process, and assess exposure.

### Exercise I — KMS in failing region

Encrypted file relies on key retrieval from a KMS in the region experiencing an outage.

**Question:** Can the copy be used?

**Hint:** Possibly not. Design independent key recovery/custody per policy and test beforehand; do not put keys beside ciphertext or invent ad-hoc bypasses.

### Exercise J — Unable to contact IC

Both chat and email are down; phone tree has outdated numbers.

**Question:** What actions are needed?

**Hint:** Update roster with owners, fallback contacts, and verification cadence; drill the voice bridge; track contact success and expiry.

### Exercise K — Incident tool unavailable

Scribe writes decisions on paper without timezones.

**Question:** How to merge post-incident?

**Hint:** Preserve original notes, add timezone/uncertainty from verifiable sources, record collection time separately, import, and review with the IC.

### Exercise L — Partial sync

Some files are new, others old on the device.

**Question:** Should this pack be used?

**Hint:** Do not treat a mixed file set as a valid release. Use versioned/atomic publishing, verify manifests, and keep the prior complete release.

### Exercise M — Runbook revoked while device offline

A dangerous command was just revoked; the responder's device has not synced yet.

**Question:** How to reduce risk?

**Hint:** Include expiry/stale warnings, revocation notices via alternate channels, owner/contact verification before high-risk actions, and periodic syncing. Never run commands based solely on old copies.

### Exercise N — OOB shares the same carrier

Corporate network fails and the OOB voice bridge also relies on the affected carrier.

**Question:** Is it independent?

**Hint:** Not enough. Threat model needs a second option in a different failure domain, approved and drilled.

### Exercise O — Readers given admin permissions

Everyone needing to read the emergency pack is granted admin rights for fast access.

**Question:** How to improve?

**Hint:** Separate doc reading, diagnostics, and change permissions. Use least privilege, scoped break-glass access, expiry, and audit.

### Exercise P — Offline copy contains a token

A production token is placed in a quick card for fast responder action.

**Question:** Handling?

**Hint:** Remove the token from the pack, handle per security incident process, evaluate revocation/rotation, and replace with controlled credential retrieval.

### Exercise Q — Drill only opens the file

Drill team marks success because they opened the PDF without testing calling the IC or verifying version.

**Question:** Was the drill sufficient?

**Hint:** No. Expand criteria to discoverability, authenticity, OOB communication, authorization, safety, and offline recording.

### Exercise R — Primary systems recover

Wiki and incident tool come back after outage; the scribe plans to delete offline notes.

**Question:** Should they delete them immediately?

**Hint:** No. Retain originals per retention, import/reconcile into primary systems, record source/timezone/collection time, and dispose of copies only per retention policy.

## 24. Common mistakes when designing emergency documentation

| Mistake | Why dangerous | Proper practice |
|---|---|---|
| Single copy in wiki | Shares failure domain with failing system | Multiple independent access paths per threat model |
| Mirror still uses same SSO/DNS | Identity/network outage makes mirror useless | Check dependencies and failure domains |
| Offline files lack versions | Unclear if documentation is still valid | Pack ID, revision, last review, and expiry |
| Hash stored unprotected beside file | Both file and hash can be swapped | Manifest from trusted source, signature verification |
| Putting secrets in PDFs | Creates hard-to-revoke credential copies | Use approved vault/break-glass workflows |
| Using personal cloud/USB | Hard to control access, malware, and retention | Managed devices/media per policy |
| Printed copies without expiry | Outdated guidance continues being used | Version, owner, review date, and recall |
| Syncing individual files in place | Creates half-old/half-new packs | Versioned/atomic releases |
| Testing only during real incidents | Gaps discovered too late | Periodic retrieval, OOB, and recovery drills |
| No contact fallbacks | Cannot coordinate when chat is down | Phone tree/voice bridge with owner and tests |
| Break-glass is a shared account | Cannot attribute user and actions | Named identity, scoped permissions, expiry, audit |
| Not checking for stale/revoked packs | Old commands can trigger secondary outages | Expiry, revocation notices, verify before high-risk actions |
| Measuring copy count only | Does not prove copies open | Measure retrieval, integrity, freshness, and drill passes |
| Deleting offline notes post-sync | Loses provenance and audit | Retain sources per retention and reconcile |

## 25. Checklist: is the emergency pack truly ready?

### 25.1. Content and dependencies

- [ ] Tier 0/Tier 1 services and emergency procedures identified.
- [ ] Wiki, IdP, DNS, VPN, storage, KMS, and communications dependencies mapped.
- [ ] Shared failure domains and single points of failure addressed.
- [ ] START-HERE, quick cards, contacts, safety, and recovery procedures complete.
- [ ] Runbooks document triggers, scope, prerequisites, stop conditions, and verification.
- [ ] Sensitive content classified and minimized.
- [ ] Zero secrets, tokens, private keys, or unnecessary customer data.

### 25.2. Distribution and integrity

- [ ] At least one independent access path tested.
- [ ] Mirrors/offline devices/media belong to approved distribution channels.
- [ ] Pack ID, version, owner, last review, and expiry clear.
- [ ] Manifest/checksum/signature verifiable per procedure.
- [ ] Readers and files open offline.
- [ ] Sync is atomic/versioned; no mixed packs created.
- [ ] Mechanisms exist to warn on and revoke old copies.

### 25.3. Access and communications

- [ ] Read access separated from admin/change access.
- [ ] Break-glass includes triggers, scope, approval, expiry, and audit.
- [ ] No static credentials inside packs.
- [ ] Devices managed and encrypted.
- [ ] OOB contacts/voice bridge/phone tree tested.
- [ ] Alternate channels have authenticity verification methods.
- [ ] Secondary fallback exists if primary OOB fails.

### 25.4. Drills and governance

- [ ] Responders know how to find the pack without opening wiki/chat.
- [ ] Drills test authenticity, freshness, and OOB communications.
- [ ] Offline incident logs have been practiced.
- [ ] Recovery sync and audit reconciliation tested.
- [ ] Every document has an owner and review cadence.
- [ ] Procedures exist for handling stale/revoked content.
- [ ] Readiness metrics have targets and owners.
- [ ] Gaps found in drills have actions, priorities, and due dates.

Five quick questions:

> **If wiki, SSO, and internal DNS all fail, where do responders open documentation?**
> **How do we know the offline copy is the right version, untampered, and unexpired?**
> **Who may read the documentation and who holds authority to make emergency changes?**
> **If chat/email fail, how are the IC and service owners contacted?**
> **When primary systems recover, how are offline notes and copies reconciled?**

## 26. Practical conclusion

Resilience is not just backing up data and services. Operations teams must also reach trustworthy guidance when the usual tools for finding documentation, authenticating, communicating, or controlling systems are unavailable.

Start with a dependency map and failure-domain analysis. Define the minimal response document set, package it into an emergency pack with versions, owners, expiry, and integrity verification. Distribute via mirrors or managed offline devices, design break-glass and OOB per policy, and separate read permissions from change permissions. Then drill locating documentation, verifying it, contacting responders, logging offline, and syncing on recovery.

An offline copy creates value only when responders can find it, open it, verify it, and understand its limits. Copies must be fresh enough to use, independent enough to survive the failure domain, and secure enough not to become a leak or source of wrong guidance.

**Test runbook accessibility before an incident strikes; do not let recovery documentation disappear with the very system that needs recovering.**
# Keeping Documentation Accessible When Primary Systems or Internal Networks Fail

A major incident can simultaneously knock out the very tools the response team relies on. Runbook wikis behind SSO become unreachable; internal chat stops delivering messages; VPN or internal DNS fails; password managers and ticketing systems also slow down or stop working. Responders still need to know escalation phone numbers, how to open an incident bridge, failover conditions, safe verification commands, data protection procedures, and how to confirm recovery.

This is a circular failure mode: operational tooling is affected, while the documentation and channels needed to restore tooling also depend on it. A runbook living only in an internal wiki can become useless at the exact moment it is needed most. A downloaded PDF that is outdated, contains secrets, or sits on a laptop that cannot unlock when SSO goes down is also not a reliable solution.

**Emergency documentation accessibility** is the capability to locate, authenticate, and use accurate operational guidance when parts of systems, identity providers, networks, or collaboration tools are unavailable. This capability must be designed as part of incident readiness: minimal core content, independent copies, backup access permissions, alternate communication channels, versioning/freshness, security, and drills.

The lesson **“Keeping Documentation Accessible When Primary Systems or Internal Networks Fail”** belongs to the **Runbooks and playbooks** chapter, **DEVOPS_INCIDENT_MANAGEMENT** module. It guides identifying hidden documentation dependencies, designing offline and out-of-band runbook packs, distributing copies in a controlled manner, ensuring integrity and freshness, emergency access during SSO/network failures, alternate communications, change governance, recovery, and periodic testing.

> **Principle:** Emergency runbooks must be accessible via at least one path independent of the failure domain they guide recovering; copies must allow verifying origin, version, and freshness; access permissions must suffice for action while remaining controlled and audited.

Architectures, timeframes, tools, and roles in this lesson are examples. Follow your organization's approved security, identity, records retention, business continuity, and break-glass policies. Never place secrets, private keys, tokens, or credentials directly inside offline runbook copies.

## 1. Learning outcomes

After this lesson, you can:

1. Explain why runbooks can lose availability alongside the systems they are meant to recover.
2. Build a dependency map for wikis, identity, DNS, networks, storage, chat, and tooling.
3. Identify the minimal document set needed during network or control plane outages.
4. Choose offline, out-of-band, and immutable copy models matching the failure domain.
5. Design backup access permissions and break-glass with audits, expiry, and owners.
6. Protect copies from unauthorized modification, leakage, and using the wrong version.
7. Manage freshness, versioning, syncing, expiry, and revocation of outdated documents.
8. Design alternate communication channels when chat, email, or SSO are unavailable.
9. Prepare usable guidance when DNS, VPN, identity providers, or wikis fail.
10. Organize offline access drills and measure document retrieval times.
11. Restore synchronization and inspect changes after primary systems recover.
12. Maintain ownership, review cadence, and readiness evidence.

## 2. Why can documentation fail within the same failure domain?

### 2.1. Wikis depend on identity and network

A wiki page can depend simultaneously on:
- Internal DNS to resolve the hostname.
- VPN or zero-trust gateway to enter the network.
- Identity Provider/SSO and MFA.
- API gateway or reverse proxy.
- Databases, object storage, and search indexes.
- CDNs/caches or JavaScript bundles.
- Certificates, secrets, and policy services.

If any dependency in this chain fails, the documentation page may fail to open even though its content sits intact in storage.

### 2.2. Operational tooling can suffer a shared incident

Examples:
- Identity provider outage cuts off SSO to wiki, chat, and cloud console.
- Internal DNS failure prevents resolving wiki and monitoring hostnames.
- Overloaded VPN concentrator blocks remote responders from entering the network.
- Ransomware or destructive admin action affects both production and internal file shares.
- Cloud region outage takes down internal status pages and document storage together.
- Office power loss knocks out printers, NAS, and LAN simultaneously.

### 2.3. Documentation must not only exist; it must be findable and usable

Documentation resilience has multiple layers:
- **Availability:** an accessible copy exists.
- **Discoverability:** responders know where to find it.
- **Authenticity:** source and integrity can be verified.
- **Freshness:** knowing whether the version is still valid.
- **Usability:** instructions are clear enough and usable under constrained conditions.
- **Authorization:** legitimate users have needed access.
- **Confidentiality:** sensitive content is not exposed beyond intended access.

Simply having an offline file without procedures to find, verify, and legitimately open it is not enough.

## 3. Identifying failure domains and dependencies

### 3.1. Building a dependency map

For each document type, record:
- Where the canonical copy lives.
- How users authenticate.
- Required network paths.
- Required DNS/hostnames.
- KMS/key or certificate dependencies.
- File reader tools and formats.
- Update owner.
- Backup/replication mechanisms.
- How to access when primary dependencies fail.

### 3.2. Example dependency matrix

| Component | Runbook dependency | Failure mode | Alternate path to consider |
|---|---|---|---|
| Internal wiki | Incident docs, service recovery | App/DB/search outage | Encrypted offline pack or independent static mirror |
| SSO/IdP | Login to wiki, cloud, and chat | IdP outage or federation issue | Approved emergency identity path |
| Internal DNS | Resolve hostnames, service endpoints | Resolver/zone outage | Verified endpoint list and backup resolvers |
| VPN/zero trust | Access management network | Gateway outage | Controlled out-of-band access path |
| Chat/email | Bridge and escalation | Messaging outage | Voice bridge, phone tree, or alternate comms |
| Password/secrets vault | Retrieve credentials | Vault/IdP/KMS outage | Break-glass process, no secrets embedded in docs |
| Ticket/incident tool | Incident records and action logs | SaaS/region outage | Minimal offline recording form, sync later |
| Object storage | Copy archives | Region/account outage | Independent account/region/media per threat model |

### 3.3. Finding single points of failure

Ask:
- Does the copy sit in the same tenant, region, account, or admin domain as the primary?
- Are users authorized to access the copy locked out by the same IdP?
- Does the backup communication channel rely on the same network carrier?
- Does decrypting the copy require a KMS sitting inside the failure domain?
- Does the file require an app only installed on corporate machines to read?
- Do responders know where copies live if both wiki and chat are down?

### 3.4. Categorizing scenarios to support

Do not build a single document set for every failure. Separate scenarios:
- Wiki lost while network and SSO still work.
- SSO lost while network still works.
- DNS/VPN or internal network lost.
- Primary cloud region or SaaS lost.
- Power/office or corporate devices lost.
- Security incident where devices or accounts may be compromised.
- Simultaneous loss of primary systems and part of backups.

The threat model determines the required degree of independence. Not every copy needs to survive every scenario.

## 4. Defining the minimal required document set

### 4.1. Designing around response tasks

In emergencies, responders typically need to:
- Recognize symptoms and declaration conditions.
- Call the right people and open coordination channels.
- Check safety state.
- Execute approved containment or failover.
- Protect data and prevent side-effect-causing operations.
- Verify recovery.
- Update stakeholders.
- Hand off and record events.

The offline pack should prioritize guidance needed to perform these tasks.

### 4.2. Minimal contents of an emergency pack

1. Critical service catalog, owners, and criticality tiers.
2. Severity, declaration, and escalation criteria.
3. Incident Command roles, roster, and fallback authority.
4. Tested out-of-band communication channels.
5. Service map and critical dependencies.
6. Most critical containment/recovery runbooks.
7. Stop conditions, safety warnings, and prohibited actions.
8. Data protection, reconciliation, and backup restore procedures.
9. Emergency access guidance and break-glass procedures.
10. Recovery verification and stand-down checklists.
11. Offline recording guide when ticketing/chat are unavailable.
12. Metadata on version, owner, last review, expiry, and how to verify integrity.

### 4.3. Prioritization tiers

| Tier | Content | Reference distribution method |
|---|---|---|
| **Tier 0 – Emergency** | Declare, contacts, safety, containment, recovery | Offline pack readily available, fast access, regularly tested |
| **Tier 1 – Critical service** | Service-specific runbooks, dependencies, validation | Encrypted mirror/offline snapshot, controlled updates |
| **Tier 2 – Supporting** | Detailed troubleshooting, architecture, known issues | Periodic mirror/cache or export |
| **Tier 3 – Reference** | Design docs, historical notes, background | Primary source and backups per retention |

Tiers are suggestions only. Organizations must classify based on business impact, recovery time objectives, and each service's risk.

### 4.4. Put safety warnings upfront

Every emergency procedure must state immediately:
- Scope and applicability conditions.
- Prerequisites.
- Irreversible impacts.
- Operations strictly prohibited without verification.
- Required approval authorities.
- How to stop and return to a safe state.

Do not force responders to read long explanations before seeing warnings that prevent data loss or security exposure.

## 5. Designing emergency pack structure

### 5.1. Easy-to-navigate layout under high pressure

~~~text
EMERGENCY-OPS-PACK/
  START-HERE.md
  VERSION.txt
  VERIFY-INTEGRITY.md
  CONTACTS/
    incident-command.md
    service-owners.md
    security-and-data.md
    vendor-escalation.md
  POLICIES/
    severity-and-declaration.md
    break-glass-access.md
    communications.md
  SERVICES/
    service-catalog.md
    dependency-map.md
    critical-service-a/
      quick-response.md
      containment.md
      recovery.md
      validation.md
  PLATFORM/
    identity-outage.md
    dns-outage.md
    network-outage.md
    cloud-region-outage.md
  RECORDING/
    offline-incident-log.md
    decision-log-template.md
    handoff-template.md
~~~

This is an illustrative layout. Use simple, universal formats openable with built-in tools on approved devices. Avoid relying on plugins, fonts, scripts, or remote rendering services.

### 5.2. START-HERE must answer within seconds

- What document pack is this?
- Who is the audience?
- Version and build date?
- How to verify signature/hash?
- Which document fits the current situation?
- Which channel contacts the Incident Commander?
- What to do if the pack is stale or unverifiable?
- Where to report after primary systems recover?

### 5.3. Searchable in multiple ways

- Table of contents by service and symptom.
- Filenames containing service ID and task.
- Simple PDF/HTML/text formats as needed.
- Index containing common keywords: IdP down, DNS, VPN, wiki unavailable.
- Offline-usable QR or short reference if printed/placed appropriately.

Do not rely on a single internal URL to find backup paths.

### 5.4. Short documents for initial actions

For critical services, create a 1–2 page quick response card:
- Trigger and scope.
- First safe checks.
- Who needs to be called.
- What not to do.
- Approved containment options.
- Verification and stop conditions.
- Link/reference to the full runbook inside the same emergency pack.

Quick cards do not replace full runbooks; they help responders start properly when time and connectivity are limited.
