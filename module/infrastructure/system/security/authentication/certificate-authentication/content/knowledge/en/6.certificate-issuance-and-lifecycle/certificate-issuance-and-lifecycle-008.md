# Certificate Inventory, Ownership, and Expiration Alerting

A digital certificate retains authentication value only as long as it remains valid for its identity, intended usage, trust chain, and validity window. In an organization with numerous services, devices, workloads, and environments, certificates are often issued by multiple CAs, stored in many locations, and managed by different operations teams. Without a centralized inventory and clear ownership, a certificate can expire without anyone receiving an alert, or be changed without updating dependent services.

Certificate inventory is the process of discovering, recording, reconciling, and maintaining information about the certificates an organization uses or is accountable for. Ownership management defines who is responsible for the service, the certificate, renewal, and incident response. Expiration alerting turns inventory data into time-bound action, helping teams replace certificates before services are disrupted.

This lesson focuses on general security governance and operations, independent of programming language, library, operating system, or deployment platform.

## Why Is Certificate Inventory Needed?

Certificates can exist in many places: public TLS endpoints, internal services, gateways, network appliances, end-user devices, workloads, document signing systems, client authentication systems, or an application's keystore. Some certificates are managed automatically by a CA or platform; some are created manually, purchased from vendors, or embedded in devices.

Relying solely on a certificate list provided by one CA risks missing certificates from other CAs, self-signed certificates, manually imported certificates, or certificates in environments disconnected from the CA. Scanning only active services risks missing client certificates, undeployed certificates, certificates in storage repositories, or temporarily stopped endpoints.

A complete inventory enables an organization to:

- Know which certificates are in use, where they reside, and for which service or subject.
- Identify certificates that are expiring soon, expired, revoked, or using configurations no longer compliant with policy.
- Find the person or team responsible for handling each certificate.
- Plan renewals, key rotations, deployments of new certificates, and decommissioning of old ones.
- Detect certificates of unknown provenance, lacking an owner, or outside approved issuance workflows.
- Support response when a private key is exposed, a CA is compromised, or trust policies change.
- Provide evidence for audits, risk governance, and service continuity planning.

The goal is not merely counting certificates. A record is useful only when it answers who owns the certificate, what resource it protects, how it can be replaced, and who will act when its status changes.

## What Needs to Be Recorded in the Catalog

An inventory record should contain enough details to identify the certificate, locate where it is used, assess risk, and coordinate handling. Not every organization needs the exact same set of fields, but the following information groups are typically needed.

| Information group | Typical fields | Purpose |
|---|---|---|
| Certificate identity | Fingerprint, serial number, issuer, Subject, SAN | Distinguish certificates and identify issuer and certified subject |
| Validity | `Not Before`, `Not After`, current status, discovery timestamp | Track validity window and usage status |
| Cryptography | Signature algorithm, key type, key size or parameters, Key Usage, EKU | Evaluate compatibility and security policy compliance |
| Trust chain | Intermediate CAs, trust anchor or trust domain, revocation status | Understand validation requirements and PKI dependencies |
| Location | Hostname, endpoint, device, keystore or storage system, environment | Locate where certificates must be deployed or replaced |
| Service and purpose | Service name, function, authentication type, protected resource | Assess impact if certificate expires or is revoked |
| Accountability | Service owner, technical owner, operations team, backup contact | Determine alert recipients and action owners |
| Lifecycle | Issuing CA, issuance method, renewal workflow, last replacement date | Plan replacement and determine automation level |
| Governance | Criticality, discovery source, approval status, exceptions | Prioritize handling and support audits |

A conceptual example record:

```yaml
certificate:
  fingerprint: "<certificate-fingerprint>"
  serial_number: "<serial-number>"
  issuer: "<issuing-CA>"
  subject: "<subject>"
  san:
    - "<service-identifier>"
  not_after: "<UTC-expiration-timestamp>"
  key_usage: "<key-usage>"
  location: "<endpoint-or-keystore>"
  service: "<service>"
  environment: "<environment>"
  owner_team: "<accountable-team>"
  renewal_method: "<renewal-workflow>"
  criticality: "<criticality-level>"
```

This is only an example data structure. Field names, formats, and storage workflows must fit organizational policy. The catalog must never contain private keys, keystore passwords, access codes, or secrets that could impersonate the subject. References to a secrets management system or controlled keystore may be stored, provided secret access permissions are managed separately.

### Unique Identification and Reissuances

A service may have multiple certificates for the same DNS name, such as during a transition from an old certificate to a new one. Subject or SAN alone must not be used as the record identifier because multiple certificates can share the same name. A fingerprint identifies a specific certificate; a serial number must be combined with the issuer because different CAs can issue the same serial number.

Upon reissuance, the new certificate usually has a different fingerprint and serial number. The catalog should preserve the relationship between old and new versions, deployment status, cutover time, and the time the old certificate was removed. Overwriting old records erases history needed for investigations and audits.

## Discovering Certificates from Multiple Sources

No single discovery source covers every certificate. Combine sources with complementary scopes and reconcile results to reduce blind spots.

| Discovery source | What it can find | Limitations to note |
|---|---|---|
| CA systems and enrollment portals | Issued certificates, requester, validity dates, and issuance details | May not know where the certificate is deployed; may miss external CAs |
| TLS endpoint scanning | Server certificates currently presented at reachable endpoints | Misses client certificates, undeployed certificates, or unreachable endpoints |
| Asset and service management systems | Relationships among hostnames, devices, applications, environments, and owning teams | May lack specific certificate details or hold stale data |
| Keystores and service configurations | Certificates referenced in configurations or storage repositories | Requires controlled access; do not collect or export private keys |
| Infrastructure platforms and cloud services | Certificates attached to load balancers, gateways, ingress, or managed services | Scope depends on accounts, regions, projects, and configured access permissions |
| Certificate Transparency (CT) | Public certificates logged to CT logs | Not a complete catalog for internal PKI or certificates outside CT scope |
| Vendors and partners | Certificates used in externally managed connections or appliances | Requires defining accountability for info sharing, alerting, and replacement |

Discovery results must be normalized, deduplicated, and linked to assets or services. Endpoint scanning can see the certificate being served without knowing which entry in the organization's configuration store it corresponds to; CA sources know a certificate was issued without knowing whether it is still in use. Reconciling both sources uncovers issued certificates that are no longer deployed and active certificates absent from the issuance catalog.

### Scope and Confidence of Discovery Data

Each record should store the discovery source, last seen timestamp, and confidence level of the link between the certificate and the service. A certificate retrieved from an endpoint confirms it was presented at that endpoint at scan time; it does not necessarily identify the business owner. A certificate from a CA proves the CA issued it, yet does not prove it was successfully installed.

Sources may miss items due to incomplete permissions, temporarily down endpoints, offline devices, caches, network segmentation, or partner systems. Therefore, inventory requires sync schedules and an owner confirmation workflow. A record must not be treated as exhaustive simply because one scan found no other certificates.

## Determining Owners and Responsibilities

A certificate needs an owner accountable throughout its lifecycle. The owner is not necessarily the Subject name in the certificate, the person who generated the CSR, or someone permitted to use the private key. A certificate may represent a service owned by one team, deployed by a platform team, and operated by a vendor.

Roles should be clearly defined:

- **Business or service owner:** accountable for purpose, criticality, and impact when the service loses authentication capability.
- **Technical owner:** understands configurations, endpoints, dependencies, and how to deploy new certificates.
- **PKI or security operations team:** manages policies, CAs, issuance workflows, audits, and incident support.
- **Approver:** confirms changes or renewals per organizational authority and procedures.
- **Backup contact or alternate team:** receives alerts when the primary owner is absent or no longer holds the role.
- **Vendor or partner:** performs contractually assigned tasks and provides proof of completion.

One person may hold multiple roles in smaller systems, yet accountability must be recorded. Certificates must not be assigned to a generic shared mailbox with no handling group or response SLA. A shared mailbox may receive notifications, yet an accountable person must confirm and track the item until closure.

### Ownership Assignment Rules

When a new certificate is discovered, the workflow should look up the owner from authoritative sources such as the service catalog, asset management system, certificate registration records, or endpoint ownership mappings. If no owner can be determined, mark the record clearly as unowned and route it to the appropriate governance group for triage.

Owners should not be inferred automatically solely from an email address in the Subject, machine name, domain name, or CSR creator. Such details can aid investigation but do not necessarily reflect current responsibility. Owners must confirm they are accountable for the service, know how to renew, and have authority to coordinate changes.

When a service changes teams, a device is handed over, or a vendor changes, the catalog must update the owner and escalation contacts. Ownership change is a lifecycle event requiring controls similar to certificate configuration changes.

## Tracking Lifecycle and Certificate Status

The catalog should represent lifecycle state rather than storing only an expiration date. States may include:

| Status | Meaning | Next action |
|---|---|---|
| Discovered | Found but source and owner not yet fully confirmed | Verify, classify, and assign owner |
| Approved/Active | Confirmed and actively used per policy | Monitor validity, trust chain, and status |
| Renewal planned | Renewal or replacement plan exists | Track progress and expected completion date |
| Issued | New certificate issued by the CA | Validate contents and prepare deployment |
| Deployed/Verified | New certificate deployed and verified at usage points | Monitor stability, update relationship with old certificate |
| Expiring | Approaching expiration threshold | Execute renewal per priority |
| Expired | Past expiration timestamp | Assess impact, perform emergency replacement, or retire |
| Revoked | Certificate has been revoked | Stop trusting, replace, and check all places still using it |
| Retired | No longer used and removed from relevant locations | Archive history and removal evidence |

Status should be updated from issuance, deployment, endpoint checks, revocation events, and owner confirmations. Do not mark an old certificate `Retired` simply because a new certificate was issued; verify every usage point has switched and the old certificate is no longer presented or referenced.

Beyond end-entity certificate expiration dates, systems should monitor validity and status of intermediate CAs, trust anchors, CRLs, and other dependencies per policy. A valid server certificate still cannot be verified if an intermediate CA has expired, been revoked, or is no longer trusted. Tracking only leaf certificates will miss root causes that break the trust chain.

## Designing Expiration Alerting

Alerts must be sent early enough for owners to verify requirements, obtain approval, issue the new certificate, deploy across usage points, and validate outcomes. Lead time depends on certificate type, service criticality, CA turnaround time, change management workflows, and automation level.

An alerting schedule might use milestones before expiration, such as 90, 60, 30, 14, 7, and 1 day(s). These are illustrative examples only; organizations must pick thresholds suited to real renewal lead times and risk. Certificates renewed automatically with thorough testing may require a different schedule from certificates on critical systems requiring manual approval or vendor coordination.

### Computing Remaining Time

Remaining time should be computed from current UTC time to the certificate's `Not After`. Storing and comparing timestamps in a consistent standard reduces errors caused by time zones, daylight saving time, or server settings. Systems also need synchronized clocks and clock-skew monitoring, since inaccurate clocks can delay alerts or generate false positives.

Logically:

```text
remaining_time = certificate.not_after_utc - current_time_utc

if certificate.status is active and remaining_time <= alert_threshold:
    create_or_update_expiration_alert(certificate, owner, remaining_time)
```

Real-world conditions must also account for revocation status, whether a replacement certificate already exists, current owner, approved exceptions, and whether prior alerts were handled. Stop sending expiration alerts for certificates already removed and confirmed retired; conversely, do not close an alert solely because a new certificate was issued if it has not yet been deployed.

### Priority Levels and Alert Schedules

Severity should not be determined solely by days remaining. Combine remaining time with service criticality, blast radius, automated renewal capability, deployment complexity, and owner certainty.

| Situation | Suggested handling level | Action |
|---|---|---|
| Plenty of time remaining, owner confirmed plan | Monitor | Keep reminder schedule and update progress |
| Reached renewal prep milestone with no plan | Action needed | Notify owner, create task, and require target completion date |
| Near expiration, critical service, or multi-team dependency | High priority | Escalate to service management and PKI team; monitor more frequently |
| Imminently expiring or expired while service is active | Urgent | Trigger incident response or emergency replacement per policy |
| Unowned or owner unresponsive | Governance risk | Route to catalog governance and service management to identify owner |
| Revoked due to suspected key compromise | Security incident | Handle immediately under compromise workflow; do not wait for expiration alert schedule |

Expiration alerts and revocation alerts are two distinct event types. A revoked certificate may require stopping trust immediately even with months of validity left. Never defer handling a revocation until the next expiration alert milestone.

## Alert Content and Handling Workflow

A useful alert must provide enough information for the recipient to act without hunting down the entire record themselves. At a minimum, include:

- Service name, environment, and certificate usage locations.
- Subject/SAN, issuer, and fingerprint or serial for exact identification.
- Expiration timestamp in UTC and remaining time.
- Criticality level and expected impact if the certificate expires.
- Service owner, technical team, backup contact, and PKI support team.
- Renewal workflow, link to work item, or internal runbook if available.
- Renewal status and required response deadline.

The handling workflow should track state and accountable people:

```mermaid
flowchart TD
    A[Detect certificate reaching alert threshold] --> B[Reconcile status and owner]
    B --> C{Verified replacement certificate exists?}
    C -- Yes --> D[Check deployment across all usage points]
    D --> E{Cutover complete?}
    E -- Yes --> F[Close alert and retain evidence]
    E -- No --> G[Track points still using old certificate]
    C -- No --> H[Send alert and create renewal task]
    H --> I{Owner responds on time?}
    I -- Yes --> J[Track issuance and deployment]
    I -- No --> K[Escalate to management and PKI team]
    J --> D
    K --> J
```

An alert should not be considered handled merely because an email or notification was sent. Require owner acknowledgment, a plan, an assignee, a target date, and evidence that the new certificate is operational. If an alert is ignored, the system must escalate automatically per defined deadlines.

### Preventing Duplicate Alerts and Alert Fatigue

Frequent scans can generate repeated identical alerts for the same certificate. Systems should use a stable certificate identifier and alert state to update an open event rather than creating a new ticket on every scan. Scheduled reminders may be sent, while preserving the same assignee and history.

Distinguish:

- **New alert:** certificate first crosses an actionable threshold.
- **Reminder:** open alert with no progress or not yet acknowledged.
- **Escalation:** response deadline exceeded or risk level increased.
- **Resolved:** new certificate deployed and verified, or old certificate removed per workflow.
- **Exception:** owner has an approved rationale to keep a certificate for a bounded period, with compensating controls and exception expiration date.

Alerts should not be silenced indefinitely merely because the owner acknowledged notification. Exceptions require an approver, scope, justification, review date, and end condition. An expiring certificate cannot be treated as safe simply because an open ticket exists.

## Renewal Workflow and Post-Replacement Verification

Successful renewal is not just receiving a new certificate file. The certificate must be issued to the right subject, hold the public key corresponding to the managed private key, comply with policy, and be deployed at every usage point.

A controlled replacement workflow typically includes:

1. Confirm owner, purpose, SANs, environment, and list of usage points.
2. Determine whether a new key pair must be generated per policy; protect the private key throughout.
3. Submit renewal or new issuance request and complete required validation and approvals.
4. Validate the new certificate: trust chain, names/identifiers, validity period, Key Usage, EKU, algorithm, and status.
5. Distribute the certificate to usage points over controlled channels and workflows.
6. Update configuration, reload, or deploy in a manner suited to the service.
7. Verify from a connecting peer's perspective that the new certificate is actually presented and accepted.
8. Monitor errors post-cutover, retain appropriate rollback plans, and confirm all usage points have switched.
9. Remove the old certificate from unneeded configs or stores; update status and history in the catalog.

During transition, old and new certificates may need to coexist for a controlled period. This helps avoid outages when multiple nodes or clients do not switch simultaneously. However, the overlap window must be bounded and old keys or certificates must not be kept longer than necessary.

If renewal fails, identify the cause: incomplete validation, unavailable CA, wrong identifier requested, incompatible key, undeployed config, or service failing to load the new certificate. Owners and support teams must know who handles each step; alerts should not simply be bounced between teams with no coordinating owner.

## Certificates Without an Owner or No Longer in Use

An unowned certificate is a governance risk because nobody is accountable for confirming purpose, renewing, or revoking it. When discovered, classify by location, service name, issuer, SAN, related asset, and discovery source. Route the record to the asset management or PKI team to identify an owner; set a resolution deadline and track until decided.

Certificates must not be deleted automatically simply because no owner was found. They may protect a rarely used service or critical appliance absent from a new inventory. Verify with infrastructure owners and observe usage points before removal. Once confirmed unused, save evidence and transition status to `Retired`.

Certificates with unknown issuers, out-of-process self-signed certs, or unaccepted algorithms must be flagged for investigation. Decisions to accept, replace, or remove must follow policy and impact; do not ignore them merely because the certificate has not yet expired.

## Operational Metrics and Reporting

An inventory program should track both data quality and remediation effectiveness. Useful metrics may include:

| Metric | Meaning |
|---|---|
| Total active certificates | Catalog size by scope and environment |
| Percentage of certificates with confirmed owner | Clarity of accountability |
| Count of unknown-provenance or unowned certificates | Inventory and governance gaps |
| Count of certificates in each expiration bucket | Workload to process over time |
| Rate of renewals completed before expiration | Lifecycle workflow effectiveness |
| Count of expired certificates still being presented | Outage risk and operational weakness |
| Mean time from alert to deployment | Responsiveness of teams |
| Rate of overdue or escalated alerts | Process compliance and coordination capability |
| Count of revoked certificates still in active use | Security risk requiring immediate action |

Metrics must be segmented by criticality, CA, environment, owner team, and certificate type. A good overall rate can mask a few business-critical certificates nearing expiration. Reports should highlight trends, exceptions, and corrective actions, not merely display raw counts.

## Common Inventory and Alerting Mistakes

| Mistake | Consequence | Control |
|---|---|---|
| Pulling data from only one CA | Misses certificates from other CAs, self-signed, or manually imported certs | Combine multiple discovery sources and reconcile periodically |
| Using Subject as unique identifier | Accidentally merges multiple certificates or loses reissuance history | Use fingerprint; combine serial with issuer |
| Omitting deployment locations | Unknown which endpoint or store needs certificate replacement | Link records to assets, services, environments, and usage points |
| Lacking an owner or owner left role | Alerts go unhandled | Maintain primary owner, backup contact, and ownership update workflow |
| Alerting only once | Notification may be missed with no follow-up | Reminders, escalation, and clear task states |
| Closing alerts when CA issues new cert | Service may still be presenting the old certificate | Close only after verifying deployment across all usage points |
| Ignoring intermediate CAs or revocation status | Trust chain can fail even while leaf certificate is valid | Track chain dependencies and revocation events |
| Storing private keys in the catalog | Increases secret exposure and impersonation risk | Store only metadata and references to protected keystores |
| Silencing alerts with indefinite exceptions | Expiration risk becomes hidden | Require approved exceptions with expiration dates and compensating controls |
| Failing to check clocks | Alerts fire at wrong times or validity checks are inaccurate | Synchronize time and monitor clock skew |

## Testing and Review Criteria

When reviewing an inventory and alerting workflow, verify:

1. Discovery sources cover internal CAs, external CAs, endpoints, keystores, devices, and managed services within organizational scope.
2. Records contain fingerprint, issuer, serial, SAN, validity dates, purpose, location, and discovery source sufficient for accurate identification.
3. Private keys and secrets are excluded from the catalog and alert payloads.
4. Business owner, technical owner, operations team, and backup contact are identified; records lacking an owner have a triage workflow.
5. Alerts trigger at exact UTC thresholds and criticality levels; validity changes or new certificates update open alerts.
6. Duplicate alerts are deduplicated or updated; reminders and escalations fire per deadlines.
7. New certificates are verified at endpoints before alerts close, and old certificates are marked retired after removal.
8. Revoked certificates are handled immediately under incident workflows rather than waiting for expiration milestones.
9. Intermediate CA certificates and critical chain dependencies are also monitored.
10. Reports distinguish active, expiring, expired, revoked, unowned, and retired certificates.

Test scenarios such as unresponsive owners, issued-but-undeployed certificates, endpoints still serving old certificates, multiple certificates sharing a SAN, unlisted CAs, client certificates invisible to TLS scans, and unreachable status stores. Testing must confirm alerts drive accountable action and close only with proper evidence.

## Conclusion

Certificate inventory must combine multiple discovery sources, identify each version by fingerprint, record usage locations and purposes, and assign an accountable owner. Expiration alerting must be based on UTC time, criticality, realistic renewal lead times, and remediation status; alerts require reminders, escalation, and proof of completion. A new certificate counts as a replacement only once verified at every usage point and the old certificate is removed per procedure. A well-maintained catalog helps organizations prevent outages, detect certificates of unknown origin, and respond rapidly when lifecycle or trust states change.
