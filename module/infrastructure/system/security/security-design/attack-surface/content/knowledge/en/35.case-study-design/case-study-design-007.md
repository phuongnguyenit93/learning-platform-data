# Marking Sensitive Assets

## Objectives

A sensitive asset is an asset requiring higher protection because unauthorized access, disclosure, modification, loss of availability, or misuse can cause significant impact. Sensitive assets are not limited to personal data or secrets. They also include credentials, encryption keys, privileged identities, control systems, security configurations, backups, release pipelines, and services holding access to many other assets.

Marking sensitive assets helps teams identify priority assets when mapping the attack surface, designing case studies, evaluating attack paths, and selecting controls. A useful label must tie to an asset identifier, classification rationale, owner, usage scope, and protection requirements. Simply labeling something "sensitive" without describing impact or related permissions makes the label hard to use for decisions.

After this lesson, learners can:

- Identify data, identities, secrets, and infrastructure that must be marked sensitive.
- Distinguish asset sensitivity from operational criticality.
- Apply consistent labels based on impact, data flows, and access permissions.
- Use labels to identify trust boundaries, prioritize controls, and build case studies.
- Review labels when assets, usage purposes, or data flows change.

## 1. Why Mark Sensitive Assets?

In a large system, not every asset carries the same value or consequence upon compromise. A bucket holding public data has different requirements from a customer profile store; a test server may be less critical than an identity system; a service account with software-release permissions can serve as a pivot point affecting many services.

Sensitivity labels provide context to:

- Prioritize assets for protection, monitoring, and testing.
- Identify attack paths leading to high-impact data, credentials, or systems.
- Set appropriate authentication, authorization, encryption, logging, backup, and change-control requirements.
- Detect data flows crossing unapproved zones or providers.
- Determine incident scope and the order of containment and recovery.
- Design case studies with clear objectives and realistic evaluation criteria.

Marking is not a security control by itself. Labels deliver value only when consumed by policies, operational processes, and asset management tools.

## 2. Identifying Sensitive Asset Groups

Look for assets across data, identities, execution capabilities, and architectural roles. One asset may belong to multiple groups.

| Asset Group | Examples | Impact If Compromised |
|---|---|---|
| Sensitive data | Customer profiles, payment data, HR records, location data | Disclosure, modification, privacy loss, or compliance breach |
| Secrets and keys | Passwords, API keys, tokens, private keys, encryption keys | Unauthorized access, impersonation, or data decryption |
| Privileged identities | Admin accounts, service principals, break-glass accounts | Config changes, identity creation, or multi-system access |
| Critical systems | Identity provider, payment service, control plane, backup platform | Service disruption or escalated control |
| Release assets | Source repositories, CI runners, signing keys, artifact registries | Compromised code or tampered artifacts released |
| Security configurations | Firewall policies, IAM policies, KMS policies, security baselines | Weakening multiple control layers simultaneously |
| Evidence and logs | Audit logs, incident evidence, forensic images | Loss of investigative capability or altered conclusions |
| Physical/OT assets | Control devices, industrial gateways, monitoring systems | Impact on physical operations and operational safety |

Do not mark only primary data stores. Identify copies, caches, queues, logs, exports, analytics environments, backups, and processing locations. A dataset can become sensitive when combined with other data, even if individual fields are not sensitive on their own.

## 3. Distinguishing Sensitivity, Criticality, and Exposure

These three attributes are related but do not replace one another:

- **Sensitivity:** the level of impact if data or access capability is disclosed, altered, or misused.
- **Criticality:** the level of operational impact if the asset becomes unavailable or untrustworthy.
- **Exposure:** the degree to which the asset can be reached from the Internet, partners, internal networks, or other identities.

For example, a backup repository may have very high sensitivity because it stores data copies, high criticality because it is needed for recovery, yet low exposure if properly isolated. A public API may have high exposure yet return only public data; it still needs resource-abuse protection despite low data sensitivity. A service account may hold no data yet carry high criticality due to deployment privileges.

Do not collapse these three attributes into one label. Record them separately so policies can make sharper decisions. When assessing attack paths, combine target sensitivity, identity privileges, entry-point exposure, and lateral movement potential.

## 4. Building a Classification Scale

Organizations should define a concise, understandable classification scale with consistent application criteria. Example:

| Level | Description | Illustrative Example |
|---|---|---|
| Public | Authorized for public release; disclosure causes no significant impact | Published marketing materials |
| Internal | Internal use only; disclosure may cause inconvenience or reveal operational details | Internal system diagrams without secrets |
| Confidential | Disclosure or modification could cause significant harm | Contracts, customer data, service configurations |
| Restricted | Very high impact; requires strict access control and monitoring | Private keys, admin credentials, special identifying data |

Level names and criteria must match actual policy. Do not self-assign legal classifications to data without basis. If an asset holds multiple data types, apply the highest requirement matching actual contents or segregate storage to enforce separate policies.

For infrastructure, also use criticality and exposure labels. For example, a server processing Restricted data may carry `sensitivity=restricted`, `criticality=high`, and `exposure=internal`. Labels must reflect current state and include an assessment date to avoid stale information.

## 5. Asset Marking Workflow

Follow a repeatable process:

1. **Identify assets:** use inventories, cloud accounts, repositories, data catalogs, identity providers, network maps, and integration lists.
2. **Identify contents and functions:** what data and permissions does the asset store, process, transmit, or control?
3. **Analyze impact:** what happens upon disclosure, modification, deletion, takeover, or outage?
4. **Trace flows:** where does data originate, which services process it, where is it stored, and with whom is it shared?
5. **Assess permissions:** which identities can read, write, administer, export data, or change policies?
6. **Assign labels:** select sensitivity, criticality, exposure, and appropriate business attributes.
7. **Assign accountability:** identify owner, classifier, approver, and review schedule.
8. **Apply policies:** tie labels to access control, encryption, logging, backups, retention, and change management.
9. **Verify:** confirm labels display accurately in the catalog and are consumed by tooling.

When multiple teams share ownership of data or services, agree on the final accountable owner. Operators can provide technical facts, while data or business owners must confirm impact and intended use.

## 6. Designing Metadata and Labels

Labels should follow a machine-readable structure for policies and automation. Illustrative example:

```yaml
asset_id: data-platform.customer-profile
asset_type: data_store
owner: customer-platform
sensitivity: confidential
criticality: high
exposure: internal
contains:
  - customer_contact
  - account_reference
access:
  read_roles:
    - customer-service
    - fraud-analysis
  write_roles:
    - customer-platform-service
controls:
  encryption_at_rest: required
  encryption_in_transit: required
  audit_access: required
review:
  classified_at: 2026-11-28
  review_due: 2027-05-28
```

This is a structural example, not a mandatory schema for every system. Store only necessary metadata; never place real data, credentials, or details enabling access into label fields. Use standardized values, validate inputs, and define handling when required fields are missing.

Labels must attach to stable identifiers like asset ID, resource ID, or repository ID. Display names can change, so never use friendly names as the sole key. For ephemeral or auto-provisioned assets, inherit labels from workload templates or policies and re-verify after creation.

## 7. Using Labels in Case Study Design

When building an attack surface case study, labels help learners see what targets need protection and why attack paths vary in severity. Case study authors should:

- Select several sensitive assets with clear scenario roles, such as data stores, identity providers, signing keys, or backups.
- Document sensitivity, criticality, and exposure separately for each asset.
- Identify owners, authorized identities, and related data flows.
- Draw trust boundaries between entry points, intermediary services, and sensitive assets.
- Provide clear evidence so learners can identify sensitive assets rather than simply giving away labels in the prompt.
- Define grading criteria: accurately spotting assets, explaining impact, tracing access paths, and proposing appropriate controls.

Never put real secrets or real personal data into case studies. Use synthetic data, fictional identifiers, and sanitized configurations. If a case study is modeled on a real system, strip details that could identify users, organizations, endpoints, or credentials.

## 8. Example: Marking Assets in a Payment System

A payment platform has these assets: transaction ingestion API, processing service, customer profile store, transaction database, service account, signing key, and release pipeline. The team classifies them as follows:

| Asset | Sensitivity | Criticality | Exposure | Rationale |
|---|---|---|---|---|
| Transaction ingestion API | Internal/Confidential depending on data | High | Internet | Public entry point capable of initiating transactions |
| Customer profile store | Confidential | High | Internal | Holds contact details and account references |
| Transaction database | Restricted | Critical | Internal | Records transactions and payment states |
| Deployment service account | Restricted | Critical | Internal | Holds privileges to alter production workloads |
| Signing key | Restricted | Critical | Restricted | Can sign artifacts or trusted messages |
| Release pipeline | Internal | Critical | Internal | Can build and distribute code to production |

When authoring the case study, the author can construct an attack path from the public API to the processing service, and then to the service account or data store. Learners should recognize that while the API has high exposure, the signing key and deployment identity could produce broader impact if compromised. The exercise requires tracing privileges, identifying trust boundaries, and proposing least privilege, secret separation, release controls, and logging.

## 9. Maintaining Labels as Assets Change

Asset classification is not a one-time task. Review labels when:

- New data is added, combined, or repurposed.
- A service is exposed to the Internet or connected to a partner.
- An identity receives additional permissions, token scopes, or administrative rights.
- Data is copied to caches, logs, backups, analytics, or another environment.
- An asset changes ownership, provider, or architecture.
- An incident reveals sensitivity or impact was underestimated.

Set review cadences based on sensitivity and rate of change. Restricted or Critical assets need more frequent reviews. Drift can be detected automatically via cloud tags, data catalogs, IAM policies, and pipeline configs; alert owners when labels violate policy.

When downgrading sensitivity, require evidence that data was removed, anonymized, or repurposed per policy. Never downgrade a label simply because an asset is infrequently accessed or transferred to another team.

## 10. Enforcing Controls Based on Labels

Labels should drive concrete actions. Examples:

| Attribute | Applicable Controls |
|---|---|
| High sensitivity | Encryption, fine-grained access control, masking, export limits, and access auditing |
| High criticality | Tested backup/restore, availability monitoring, and strict change processes |
| Internet exposure | Perimeter protection, strong authentication, rate limits, periodic testing, and traffic monitoring |
| Restricted credentials | Secret manager, rotation, least privilege, and restricted direct access |
| Restricted signing keys | Hardware-backed protection where appropriate, dual control, and signing audits |
| Sensitive evidence | Immutable storage, access control, and chain of custody |

Policies must specify behavior when labels are missing, wrong, or invalid. For newly created unclassified assets, apply conservative defaults until the owner confirms. Avoid allowing arbitrary self-downgrading of labels to bypass controls.

## 11. Common Mistakes

- **Marking only data:** misses identities, keys, pipelines, and configurations with broad rights. Classify supporting and control assets as well.
- **Merging sensitivity with criticality:** fails to distinguish data-exposure damage from outage damage. Record each attribute separately.
- **Using vague labels:** "important" specifies no protection requirements. Use a clear taxonomy and criteria.
- **Omitting owners:** nobody is accountable for confirming and updating labels. Assign technical and business owners.
- **Not tracing copies:** sensitive data can appear in logs, caches, and backups. Track the entire data lifecycle.
- **Trusting user-declared labels:** may be erroneous or downgraded. Reconcile against data sources and automated policies.
- **Not reviewing when exposure changes:** internal assets can become public after network changes. Trigger reclassification on config changes.
- **Putting real data into case studies:** introduces disclosure risk. Use synthetic data and remove real identifiers.

## 12. Sensitive Asset Marking Checklist

- [ ] Data, identity, secret, infrastructure, and release assets are identified.
- [ ] Stable identifiers, asset types, and owners are recorded.
- [ ] Impact of disclosure, modification, loss of availability, or takeover is assessed.
- [ ] Sensitivity, criticality, and exposure are recorded separately.
- [ ] Data, copies, consumers, and access rights are traced.
- [ ] Labels follow an organization-approved taxonomy.
- [ ] Labels are linked to enforceable control policies.
- [ ] Labels are verified in inventories and management tooling.
- [ ] Synthetic data is used when placing assets into case studies.
- [ ] Labels are reviewed when data, permissions, owners, or exposure change.

## Conclusion

Marking sensitive assets creates the context needed to prioritize protection for high-impact assets. Useful labels must rest on contents, permissions, data flows, and exposure; distinguish sensitivity from criticality; have owners; and connect to concrete policies. When labels are maintained across changes and used consistently in case studies, organizations can map attack paths to critical assets and select mitigations grounded in real impact.
