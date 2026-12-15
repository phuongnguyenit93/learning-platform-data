# Public sharing alert — Monitoring and Alerting When Data Is Shared Publicly Beyond Approved Scope

## 1. What Is a Public Sharing Alert?

A **Public sharing alert** is the capability to **detect, assess risk, notify, and coordinate response** when a data asset becomes accessible to **people or systems outside its approved audience**—especially via the Internet, "anyone with the link" URLs, public repositories, object storage, dashboards, or SaaS apps. The system checks more than a boolean `public=true` flag; it must understand **effective access permissions**, data provenance, classification, sharing purpose, recipients, and distributed copies.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this is a full-lifecycle monitoring capability: inventorying and sensitivity labeling → defining recipients and purpose → applying masking/minimization → configuring sharing permissions → detecting drift → revoking permissions or narrowing scope → investigating copies, retention, and deletion. High-quality alerting helps **prevent unnecessary public exposure**, though it does not replace foundational security controls such as least privilege, private-by-default settings, network boundaries, DLP, encryption, or auditing.

For example, support creates a CSV file to handle a ticket and uploads it to a shared folder for peer review. If the folder grants `anyone_with_link: viewer`, anyone outside the organization can read the file even if the URL never appears in search engines. A scanner looking only for emails inside the file may miss that order IDs and timestamps still uniquely link customers; a checker inspecting only file-level permissions may miss permissions **inherited from the parent folder**.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish `public`, `anyone with link`, `external sharing`, `organization-wide`, `signed URL`, and effective exposure.
2. Inventory data assets, derived copies, sharing surfaces, and classification labels.
3. Model effective audiences across ACLs/IAM, inherited permissions, application routes, CDNs, and SaaS links.
4. Design event-driven detection paired with periodic reconciliation so no permission changes slip through.
5. Define severity by classification, scope, reachability, and exposure duration without equating exposure to a confirmed breach.
6. Design alert schemas, deduplication, time-bounded suppression, ownership assignment, and escalation.
7. Design guarded auto-remediation without disrupting legitimately published public content.
8. Collect minimal evidence and separate configuration exposure from actual access/download.
9. Handle Git secrets, cloud buckets, public dashboards, document links, API endpoints, logs, and third-party copies.
10. Implement policy-as-code, pseudocode, test cases, a case study, and an incident runbook.

### 1.2. Key Takeaways

- **Publicly accessible** does not automatically mean external parties actually read the data.
- **Absence of access logs** does not prove nobody read it, because logs may be disabled or lack read coverage.
- **Unguessable URLs** or expiring links do not automatically equal private access.
- **Never auto-lock every public resource** when assets are legitimately published under approved contracts.
- A useful alert clearly specifies **which asset, what data, which permissions, who can access it, since when, under what policy, and what safe action to take**.

## 2. Types of Public Sharing and Unintended Publication

Public accessibility spans a spectrum, not a single boolean.

| Sharing Type | Example | Access Scope / Risk |
|---|---|---|
| **Internet public/anonymous** | Bucket object or webpage needing no login | Anyone with route and network reachability can view |
| **Anyone with link** | Unrestricted document link | URL acts as a bearer capability under service policy |
| **External invited users** | File shared with non-company emails | Recipient-bounded, yet still requires review |
| **Entire organization** | `all_employees` granted read | Not public Internet; may still violate scope |
| **Partner domain** | Granted across an entire contractor domain | May include more people than intended |
| **Authenticated customer portal** | Login required yet authorization flawed | IDOR/BOLA and cross-tenant access risk |
| **Time-limited signed URL** | Expiring object download URL | Anyone holding URL while valid can access depending on policy |
| **Public Git repository** | Source code and committed fixtures | Both current tree and commit history/forks |
| **Search-indexed document** | Crawled public webpage/drive doc | Likely persists in external caches |
| **CDN-served object** | Public CDN route pointing to object | Private bucket still served publicly through CDN |
| **Public BI/dashboard** | Public embed or guest access | Both aggregates and drill-downs may leak |
| **Public logs/artifacts** | CI artifacts, debug dumps, status pages | Secrets/PII can appear unexpectedly |
| **Unlisted media/resource** | File URL omitted from sitemap | Lack of listing does not restrict access |

### 2.1. "Anyone with Link" Rarely Means "Only Email Recipients"

A document with `anyone_with_link` can be forwarded freely. Sharing the URL inside an internal group does not stop outsiders from learning or using it. Alerts must inspect the **effective audience of the permission**, not merely who received the link originally.

### 2.2. External Sharing Is Not Always Public

Sharing with an authenticated external auditor under contract may be valid and is not the public Internet. Conversely, an internal asset readable by `all_employees` may breach need-to-know even without Internet exposure. Policies must separate tiers instead of collapsing everything into one severity.

### 2.3. Legitimately Public Content

Public API docs, product catalogs, or press releases are intentionally public. Track **approvals, owners, purposes, classifications, and versions**; never grant blanket exceptions to an entire folder or every file named `public`.

## 3. Threat Model and Exposure Pathways

### 3.1. Actors

- Internal users accidentally clicking "Share to anyone."
- Service accounts or migration scripts loosening ACLs excessively.
- Developers pushing test datasets or secrets to public repos.
- Contractors forwarding files to out-of-scope recipients.
- API clients hitting unauthenticated routes or swapping tenant IDs.
- Outsiders finding resources via search engines, forwarded URLs, logs, or metadata.
- Attackers exploiting leaked signed URLs or misconfigured CDNs/object storage.
- SaaS connectors syncing data into public workspaces automatically.
- Privileged admins bypassing approval workflows.

### 3.2. Priority Assets

| Asset | Typical Sensitive Data | Publication Path |
|---|---|---|
| Customer export | Email, phone, account, order data | CSV/link/bucket |
| Support ticket | Chat text, attachments, identifiers | Public ticket, shared folder |
| Marketing dataset | Contacts, segments, device IDs | Audience link, exported report |
| BI dashboard | Small-group reports, drill-through rows | Public embed, guest link |
| Test artifact | Screenshots, HAR, XML, heap dumps | Public CI artifacts |
| Source repo | `.env`, secrets, PII fixtures | Public Git, forks/history |
| API endpoint | Sensitive JSON, logs, diagnostics | Anonymous route, BOLA |
| Static site/CDN | PDFs, invoices, private images | Public origin and cache |
| Cloud volume snapshot | Database records, credentials | Public/cross-account share |
| Notebook/ML artifact | Prompts, training records, embeddings | Public project/bucket |
| Object storage | Logs, backups, versioned exports | ACL/policy/anonymous link |

### 3.3. Exposure Severity Must Reflect Effective Access

An object lacking an explicit object-level public ACL can still be served publicly via a bucket policy or CDN route. A SaaS folder with inherited `anyone` permissions exposes child files even when each file's direct sharing pane looks restricted. An API protected at the gateway can still leak if the backend accepts direct alternate routes.

### 3.4. Detection Does Not Replace Authorization

Alerts arrive **after a signal occurs**. Preventive controls remain private-by-default defaults, tight IAM, short-lived links, outbound DLP gates, explicit approvals, and secure APIs. Never leave resources public assuming monitoring will catch problems in time.

## 4. Building Data Maps, Labels, and Public Sharing Inventories

Meaningful public-sharing checks require knowing **what an asset is and what content sits inside it**.

### 4.1. Asset Inventory Record

~~~yaml
sharing_asset:
  asset_ref: export-opaque-42
  asset_type: object_storage_csv
  source_asset_ref: catalog/customer-orders
  owner_ref: commerce-data-owner
  environment: production
  tenant_scope_ref: tenant-opaque-A
  classification: confidential
  data_categories:
    - customer_contact
    - order_metadata
  approved_purpose_ref: support_case_resolution
  approved_audience_ref: approved_support_staff
  approved_external_recipients: []
  current_storage_ref: protected-bucket/opaque-object-42
  generated_by_ref: support-export-service
  created_at: 2026-11-30T08:00:00Z
  data_retention_ref: policies/support-export-retention
  sharing_policy_ref: policies/confidential-share
  content_lineage_ref: export-lineage-42
  version_ref: object-version-5
~~~

This YAML illustrates a data catalog record, not live cloud infrastructure config. Opaque refs can still link back to individuals and require dedicated access controls and retention.

### 4.2. Essential Additional Fields

- Business/data owner and connector operational owner.
- Classification labels of both **source and output**, not merely folder names.
- Presence of direct identifiers, credentials, free text, small groups, or sensitive attributes.
- Approved audience/purpose/recipients and legal/policy basis for public access where permitted.
- Source system, object version, and content hash/digest where authorized and needed.
- Current effective permissions, inheritance chains, share links, and cross-account grants.
- Last modified time, actor/workload, change event, and exposure duration.
- Known copies: CDN/caches, downloads, exports, Git forks, vendor replicas.
- Retention and deletion workflows for each representation.

### 4.3. Classification of Derived Data

A file with masked emails may still expose account IDs, rare attributes, or precise timestamps that re-identify users. Never automatically mark derived output `public` simply because masking ran. If a report isolates 1 person in a statistical cell, aggregation may not sufficiently reduce risk.

### 4.4. Never Decide Classification by Filename

`public_report.csv` can contain PII; `invoice_internal.pdf` might be validly cleared for publication post-redaction. Rely on inventory, provenance, content classification, audience policy, and evidence—never filename regexes alone.

## 5. Effective Audience: Computing Actual Permissions Instead of Checking a `public` Flag

Sharing mechanics vary across object storage, SaaS, Git, CDNs, APIs, and BI. Define an **abstract permission model** for consistent evaluation while delegating to provider adapters that accurately capture real semantics.

### 5.1. Components to Evaluate

~~~text
effective_access(asset, audience) =
    resource-level permissions
  + inherited folder/container permissions
  + organization/account/project IAM policies
  + explicit share links or tokens
  + network/edge/CDN/API routing capabilities
  + active credentials and user/group memberships
  + provider-specific blocking controls
  + time/scope constraints and exceptions
~~~

This expression is an analytical model, **not literal arithmetic**: an explicit deny, account-level public-access block, restricted network route, or policy condition can nullify a grant. Evaluate using **true provider semantics**, rather than naively summing grants.

### 5.2. Audience Taxonomy

| Audience | Example | Classification |
|---|---|---|
| `anonymous_internet` | Unauthenticated access | Public |
| `anyone_with_link` | Bearer link capability | Public-capability |
| `all_authenticated_users` | Entire platform | Overly broad |
| `all_employees` | Internal organization | Internal-broad |
| `external_domain` | Whole partner domain | External-broad |
| `named_external_users` | Explicit user list | External-scoped |
| `approved_project_group` | Approved project members | Restricted |
| `tenant_scoped_roles` | Users bound to tenant/assignment | Restricted if verified |
| `temporarily_signed_link` | Signed URL with TTL | Time-bound capability, not private by default |

### 5.3. Evaluation Must Trace Real Viewer Paths

For SaaS documents, inspect link permissions and inheritance. For object storage, inspect object/bucket/account policies plus proxy/CDN/signed-URL routes. For APIs, evaluate routing and authorization for anonymous requests—without scanning production via unauthorized access or leaking sensitive URLs during probes.

### 5.4. Unknown Does Not Equal Safe

When permissions cannot be read due to API rate limits, missing privileges, or provider downtime, alerts must record `EFFECTIVE_ACCESS_UNKNOWN` and schedule retry/escalation. Never drop an alert merely because a failing adapter returned an empty permission list.

## 6. Cloud Object Storage: Bucket Policies, ACLs, CDNs, and Snapshots

### 6.1. Distinct Permission Layers

In cloud object storage, public exposure can stem from resource ACLs, bucket/container policies, inherited project IAM, signed URLs, static website hosting, gateway proxies, or CDN distributions. Account-level public access blocks exist on some providers, yet effective enforcement depends on resource type, policy structure, versions, and activation timing.

### 6.2. Do Not Equate Configured Permissions with Effective Anonymous Read

A public grant may be neutralized by an organization-wide deny. Conversely, a private bucket may still serve content publicly through a static site or CDN origin route. Perform **both configuration assessments and authorized path-level checks**, recording evidence per path.

### 6.3. Copies, Versioning, and Replication

If object version V3 leaked before ACLs were tightened on V4, older versions, cross-region replicas, or exported archives may keep permissive policies. Cloud snapshots can also be shared to external accounts for restoration. Each version and copy has an independent lifecycle: never report "fixed everywhere" after updating only the current object.

### 6.4. Never Apply One CLI Assumption Across All Clouds

Cloud providers implement IAM, signed URLs, and static hosting with differing semantics. Inspection and remediation require **provider-specific adapters**, exact target identity, account/project/region, explicit actions, expected versions/ETags, and rollout reviews—never assume one API pattern works identically across AWS, Azure, and GCP.

### 6.5. Protect Origins Behind Public CDNs

If a CDN reads from a private origin yet exposes a public route, content classification and purpose still govern exposure: "private storage" does not stop external fetches via the CDN. Alerts should include **edge/public URLs and origin bindings** for inventoried assets.

## 7. SaaS Documents and "Anyone with the Link"

### 7.1. Sharing Modes to Distinguish

Collaboration platforms commonly offer:
- Specific authenticated users.
- Team or group members.
- Anyone inside the organization.
- Invited external guests.
- Anyone with link (viewer/editor).
- Published-to-web or public embed.
- Shared folder inheritance or org-level policy overrides.

Exact labels and semantics vary by vendor and edition. A UI badge reading "restricted" does not preclude published duplicates or public parent folders.

### 7.2. Inherited Permissions and Ownership

A file carries direct permissions alongside grants from parent folders, shared drives, team sites, or domain defaults. Tightening a file's own link settings may leave parent-inherited public links intact. Detection must compute **effective grants**, not simply `file.permissions[]`.

### 7.3. Bearer Links and Access Tokens

Anyone-links, signed URLs, and short tokens act as forwardable capabilities. Even short TTLs do not guarantee nobody downloaded the file before expiration. Never paste raw share URLs into alert channels or logs since the URL itself grants access; log protected references or reviewed hashed fingerprints instead.

### 7.4. Public Documents May Be Copied Before Revocation

While access stays open, viewers can download, print, or copy files, and crawlers may cache them. Revoking permissions stops future access along that path without deleting copies already taken. Incidents must assess access/download evidence and recipients within observable limits.

## 8. Public Git Repositories, Source Control, and CI Artifacts

### 8.1. A Secret Removed from HEAD Still Persists

Git preserves history, tags, clones, and forks. Committing a sensitive fixture or credential into a public repo leaves old commits, caches, and forks exposed even after removing it at HEAD. Prioritize **revoking/rotating credentials**, securing exposed data, and mapping spread; history rewrites are partial remediation and demand coordination.

### 8.2. Public Build Artifacts and Logs

CI test reports, screenshots, HAR captures, coverage files, crash dumps, container layers, and release bundles can be exposed publicly even when source code is private—or vice versa. They frequently carry request headers, customer records, bearer tokens, and internal infrastructure details.

### 8.3. Key Signals to Monitor

| Signal | Example | Assessment Focus |
|---|---|---|
| Repo private → public | Visibility change event | Audit all history and artifacts per policy |
| New secret detected in public repo | Real or synthetic token pattern | Prioritize credential invalidation if active |
| Artifact visibility public | Build report/ZIP | Review contents and classification |
| External collaborator added | New principal/domain | Review scope and business need |
| Public fork/mirror | Code/data replicated | Map copy recipients and revocation limits |
| Public release asset | DB fixture, debug dump | Confirm publisher intent and purpose |
| CI log exposure | Raw env vars, HTTP headers | Enforce retention and incident response |

### 8.4. Never Auto-Delete or Auto-Private Entire Repositories Blindly

Open-source docs or public SDK repos are legitimately public. If a single token requires rotation and history cleanup, automatically flipping an entire repo private can breach SLAs or contracts. Policies should separate **preventing future exposure, rotating credentials, restricting affected assets, preserving evidence, and requiring approvals**.

## 9. Public APIs, BI Dashboards, and Unprotected URLs

### 9.1. Unauthenticated APIs Are Not Always Misconfigurations

A public product-pricing API aligns with business intent. However, endpoints returning customer profiles, invoice PDFs, ticket threads, or raw logs without authentication/authorization are critical flaws. Combine **route inventories, API schemas/classifications, authorized audiences, and approved probes**.

### 9.2. BOLA/IDOR Differs from Public Object ACLs

An authenticated endpoint where tenant A swaps `customer_id` to read tenant B is not "anonymous public" in the narrow sense, yet constitutes **unauthorized cross-tenant sharing**. Maintain dedicated monitoring categories so ownership and severity do not get missed merely because authentication succeeded.

### 9.3. Public Dashboards Can Leak via Drill-Through

A dashboard displaying public sales aggregates can leak transaction-level PII if "download underlying rows" stays enabled. Inspect **effective dataset permissions, guest/embed scopes, export controls, filters, sharing history, and snapshot caches**—never judge safety by dashboard title alone.

### 9.4. Unguessable URLs Do Not Replace Access Control

~~~text
https://reports.example.invalid/download/9d1a7b.../invoice.pdf
~~~

If knowing the URL lets anyone download an invoice without identity checks, it operates as a bearer capability; TTLs and randomness mitigate guessing yet never equal authenticated authorization. URLs leak via email forwards, `Referer` headers, browser histories, logs, and helpdesk tickets.

### 9.5. Public Docs vs. Secrets in Queries or Paths

Swagger/OpenAPI docs safely publish API specifications without exposing live records, unless sample requests/responses embed default tokens or real customer payloads. Scan doc examples under classification rules, and keep raw PII out of URLs and route identifiers.

## 10. Detection Architecture: Events Combined with Periodic Reconciliation

Detect public sharing **as early as possible**, while preventing missed detections when providers drop/delay events, webhooks break, or parent-folder permissions shift.

~~~mermaid
flowchart TD
  A["SaaS / cloud audit events"] --> D["Event collector + normalization"]
  B["Periodic provider inventory"] --> E["Effective permission evaluator"]
  C["Data catalog + classification"] --> F["Policy decision engine"]
  D --> E
  E --> F
  F --> G{"Authorized audience & purpose?"}
  G -->|"Yes"| H["Record compliant decision"]
  G -->|"No / unknown"| I["Risk score + alert dedupe"]
  I --> J["Owner notification + workflow"]
  J --> K["Containment / approved remediation"]
  K --> L["Re-read effective access"]
  L --> M["Evidence and case lifecycle"]
  E --> N["Reconciliation drift detection"]
  N --> F
~~~

### 10.1. Event-Driven Signals

- File permissions switched to `anyone`.
- Public links created or published.
- Bucket policies or ACLs modified.
- Public access blocks disabled or bypassed via exceptions.
- New CDN distributions/routes, static site hosting, or sharing rules.
- Repository visibility switched private → public.
- New BI dashboard public embeds or guest links.
- Exports/reports written into externally shared folders.
- Sharing extended to external domains or org-wide groups.
- Policy exceptions approved, expired, or revoked.
- Object versions or classifications changing while active sharing persists.

### 10.2. Why Periodic Reconciliation Is Essential Alongside Events

- Providers do not emit events for every configuration mutation.
- Events can arrive late, duplicated, out of order, or drop during collector outages.
- Inherited permissions shift when a **parent folder** changes, not the child file.
- New files get uploaded into **already-public folders**.
- CDN and static web routes sit outside storage ACL APIs.
- DLP classifications can update after a file was shared.
- External vendors or offboarded accounts lose event subscriptions.

A **periodic effective-access scan** driven by the asset inventory catches drift even when event streams go silent. Set cadence by risk, SLA, and platform limits rather than forcing one fixed interval across all assets.

### 10.3. Event Time vs. Observation Time

Track distinct timestamps: `changed_at` (provider recorded change), `detected_at` (sensor ingested event), `evaluated_at` (policy ran), `alerted_at` (notification sent), and `contained_at` (permissions restricted/revoked). Recording detection time alone hides how long exposure remained open.

### 10.4. Failing Pipelines Must Emit Health Signals

If connectors lose read rights or hit provider rate quotas, never equate "no alerts" with "safe." Emit coverage/last-success metrics, unknown states, adapter health checks, queue backlogs, and escalations.

## 11. Event Normalization, Identity, and Provenance

### 11.1. Normalized Event Model

~~~json
{
  "event_ref": "share-event-opaque-42",
  "event_type": "sharing.effective_access_changed",
  "provider_ref": "approved-document-provider",
  "provider_event_ref": "provider-event-42",
  "asset_ref": "asset-opaque-42",
  "resource_version": "version-5",
  "environment": "production",
  "tenant_scope_ref": "tenant-opaque-A",
  "actor_ref": "actor-opaque-6",
  "observed_change": {
    "old_audience": "project_team",
    "new_audience": "anyone_with_link",
    "granted_actions": ["read", "download"],
    "inheritance_source_ref": "parent-folder-opaque-2"
  },
  "provider_changed_at": "2026-11-30T07:55:00Z",
  "collected_at": "2026-11-30T07:55:10Z",
  "sensor_ref": "sharing-event-collector-v2",
  "raw_document_link_logged": false
}
~~~

### 11.2. Never Trust Client-Submitted Status Events

If an endpoint accepts "file made private" events from unauthenticated webhooks or clients, attackers can spoof false clearances. Verify **event origin, webhook signatures/auth, replay protection, provider account, workspace, resource ID, schema version**, and event integrity per provider contract.

### 11.3. Actor Attribution Does Not Prove Intent

An event's `actor_ref` may reflect a service account, automation script, or delegated role. Never automatically assume the named actor acted maliciously; verify change tickets, API audits, and owner context. Alerts guide remediation rather than attributing personal blame from incomplete telemetry.

### 11.4. Handling Duplicates and Out-of-Order Events

Events arrive duplicated or out of order. Deduplicate via provider event IDs, resource versions, checkpoints, and idempotent processing. A stale `public=true` event must not reopen an alert already verified private at a newer resource version unless fresh exposure is observed.

### 11.5. Never Log Raw Share URLs or Credentials

A file URL carrying a bearer token acts as a secret. Keep **asset refs, permission refs, or RBAC-gated console links** in events, logs, and alerts—never paste raw readable links into broad company ticketing systems.

## 12. Policy Decisions: Approved Sharing vs. Misconfiguration

Switching to public is not automatically an incident. Decisions evaluate **data classification, purpose, owner, recipient, environment, approvals, and expiration**.

### 12.1. Illustrative Evaluation Rules

| Classification | Effective Audience | Approval | Policy Outcome |
|---|---|---|---|
| Public-approved | Anonymous | Active, matching version | Allow/monitor |
| Internal | Anyone with link | None | Alert |
| Confidential | External invited users | No recipient approval | Alert/review |
| Restricted | Anonymous | Regardless of filename | Critical review/containment |
| Confidential | Named partner group | Contractually approved | Allow within scope |
| Internal | Entire organization | Broad access unneeded for purpose | Over-sharing review |
| Confidential | Short-lived signed URL | Approved export operation | Allow/monitor token audience |
| Unknown classification | Anonymous | Unverified | Elevated review, never default safe |
| Public-approved | Anonymous | Version overwritten with new PII | Re-review/alert |
| Confidential | Inherited from public parent folder | No explicit grant on file | Alert per effective audience |

### 12.2. Re-Evaluate Labels When Content Changes

A public product catalog file overwritten with a customer export constitutes an exposure even though permissions stayed constant. Detection must subscribe to **content/classification changes** and reconcile existing sharing grants.

### 12.3. Approvals Are Never Perpetual Licenses

A public-sharing exception requires **owner, purpose, recipient, resource/version scope, expiration/review date, permitted actions, and review ID**. Re-evaluate on expiration or classification escalation; never auto-renew exceptions without explicit confirmation.

### 12.4. Deny vs. Review vs. Monitor

`restricted + anonymous` calls for high-severity alerts and rapid containment, whereas `internal + org-wide` may warrant low/medium review. Automated remediation must still weigh operational impact, respect provider semantics, and preserve data. Tiered actions require clear owners and evidence rather than deferring accountability.

## 13. Severity Model: Impact, Likelihood, and Confidence

Effective severity avoids both extremes: marking every config change Critical or dismissing every public link as Low.

### 13.1. Factors to Weigh

| Factor | Key Question |
|---|---|
| Sensitivity | Contains PII, secrets, financial, health, legal, or customer records? |
| Audience | Anonymous Internet, anyone-link, external domain, or named users? |
| Permissions | Read, download, write, comment, edit, or re-share? |
| Reachability | Does an effective path work via CDN/API/alternate routes? |
| Volume | Single small file or millions of records? |
| Data uniqueness | Stable IDs, rare rows, free text, and re-identification risk? |
| Duration | When exposure began, age, and sensor freshness gaps? |
| Copies | Known forks, downloads, caches, or external exports? |
| Intent/approval | Does public sharing match approved purpose and version? |
| Tenant blast radius | Single tenant or cross-tenant dataset? |
| Compensating controls | Authentication, expirations, revocations, or network bounds? |
| Evidence confidence | Config event, effective policy, or authorized reachability check? |

### 13.2. Illustrative Severity Matrix

| Scenario | Suggested Severity | Rationale |
|---|---|---|
| Approved public product catalog | No incident / monitor | Active owner/approval |
| Internal onboarding note with anyone-link, no PII | Review/Medium per policy | Over-scoped yet lower impact |
| Confidential support CSV with anyone-link | High | Personal data and download capability |
| Restricted DB dump readable anonymously | Critical | Large scale/high sensitivity |
| Active credential in public repo | Critical / credential response | Directly exploitable |
| Public BI aggregate with 1-person cell | High review | Re-identification risk |
| Unknown object classification + anonymous read | Elevated triage | Missing evidence; never assume safe |
| Approved external collaborator | No incident / monitor | Valid recipient requiring expiration tracking |
| Public write permission on test bucket | Security severity per scope | Integrity/malware risk, even without PII |

### 13.3. Keep Confidence Separate from Severity

A "public ACL" signal carries high confidence regarding configuration yet low confidence regarding actual reachability if a higher-level deny applies. Conversely, verified anonymous access on an unclassified object carries high reachability confidence yet unknown PII risk. Track **severity, confidence, and classification coverage** separately without collapsing nuance into one opaque score.

### 13.4. Never Assume Downloads Occurred Without Evidence

Missing traffic logs ≠ zero downloads; existing traffic logs ≠ confirmed reading or exfiltration. Distinguish `configured_public`, `effective_reachability_verified`, `third_party_access_observed`, `download_observed`, and `content_exfiltration_confirmed` strictly per evidence.

## 14. Alert Engineering: Schema, Ownership, and Actionability

An alert stating only "A file is public" leaves responders blind to severity, verification steps, and authority boundaries.

### 14.1. Minimum Alert Payload

~~~json
{
  "alert_ref": "public-share-alert-opaque-42",
  "rule_id": "CONFIDENTIAL_PUBLIC_ACCESS",
  "rule_version": "2026-11-30-v1",
  "asset_ref": "asset-opaque-42",
  "asset_type": "document",
  "environment": "production",
  "tenant_scope_ref": "tenant-opaque-A",
  "classification": "confidential",
  "effective_audience": "anyone_with_link",
  "permitted_actions": ["read", "download"],
  "approval_state": "none_found",
  "first_observed_at": "2026-11-30T07:55:10Z",
  "last_verified_at": "2026-11-30T07:55:45Z",
  "severity": "high",
  "confidence": "high_for_configured_sharing",
  "actual_access_state": "unknown",
  "owner_ref": "commerce-support-owner",
  "required_action": "review_and_restrict_unapproved_public_link",
  "case_ref": "CASE-SHARING-42",
  "evidence_protected_ref": "protected/evidence/sharing-42",
  "raw_share_url_in_alert": false,
  "raw_document_content_in_alert": false
}
~~~

### 14.2. Actionability Requirements

Alerts should supply:
1. **Resource identity** resolvable inside a protected console.
2. Policy match rationale and classification.
3. Effective audience and specific granted actions.
4. Owner, environment, tenant scope, and change provenance.
5. Change and observation timestamps.
6. Confidence levels, false-positive caveats, and required verification checks.
7. Next action/approval expectations and escalation deadlines where applicable.
8. Protected evidence references—zero raw data.
9. Deduplicated case state and follow-up owner.

### 14.3. Never Attach Exposed Files to Alerts

Broadcasting security alerts to broad chat channels or email lists creates **new PII copies**. Include opaque asset refs/labels and RBAC-protected console links; let authorized analysts inspect content only inside restricted review workspaces when needed.

## 15. Deduplication, Suppression, Noise Control, and Alert Storms

### 15.1. Deduplication Key

A single resource shared across multiple layers (folder/parent/asset), sensors, or retries can trigger 100 alerts for one issue. Consider:

~~~text
dedupe_key =
    normalized_asset_ref
  + effective_audience_class
  + violation_rule_id
  + resource_version_or_epoch
  + relevant_permission_source_ref
~~~

This pattern is illustrative, not universal. If content or classification escalates, severity may still need bumping even when audience stays constant.

### 15.2. Valid Suppressions

- Public catalogs with active approval matching resource, version, and purpose.
- Approved migrations with time-bounded public distribution.
- Synthetic test artifacts shared strictly in isolated test contexts.
- Verified false positives where higher-level denies genuinely block access.

Every suppression requires an owner, reason, expiry, scope, and revalidation triggers. Never mute entire `public_*` rule families to quell storms.

### 15.3. Avoid Notification Spam Without Hiding Regressions

Revoking and later re-enabling a public link constitutes a new exposure, never suppress it indefinitely. Overwriting a synthetic object with confidential data must immediately re-evaluate. Parent/folder grouping is valid only while keeping an explicit inventory of **affected child assets**.

### 15.4. Handling Folder-Change Alert Storms

Changing permissions on a shared parent folder can expose thousands of files simultaneously. Generate a **parent incident** summarizing verified child counts, prioritizing sensitive children with pagination and reconciliation—never fire thousands of emails containing identifying filenames.

## 16. Detection Coverage and Quality: Controlling Blind Spots

### 16.1. Coverage Dimensions

| Dimension | Key Question |
|---|---|
| Providers | Are all key clouds, SaaS apps, repos, and BI platforms integrated? |
| Accounts | Are any tenants, org units, legacy accounts, or test environments skipped? |
| Asset types | Files, folders, buckets, snapshots, links, APIs, CDNs, artifacts? |
| Visibility mechanisms | ACLs, policies, inherited permissions, published links, embeds? |
| Classification | Source/derived labels, content scans, and unknown states tracked? |
| Time | Event latency, scan cadence, missed intervals, backfills? |
| Permissions | Can scanners read IAM metadata without touching raw data? |
| Copies | Versions, replicas, exports, vendor links tracked? |
| Policy exceptions | Do exceptions carry expiries and scope reviews? |
| Remediation | Can effective audience reductions be re-verified post-action? |

### 16.2. Common False Negatives

- Reading object ACLs while ignoring bucket policies or CDNs.
- Reading file-level permissions while ignoring parent folder inheritance.
- Scanning one cloud account while skipping other regions/projects.
- Listening only to share events while ignoring new uploads into already-public folders.
- Scanning filenames/extensions while missing JSON/CSV/embedded secrets.
- Inspecting only latest object versions while overlooking older versions/replicas.
- Auditing web links while omitting BI public embeds and API downloads.
- Monitoring only new public grants while missing content changes on already-public assets.
- SaaS connectors losing permissions, returning empty lists, and letting dashboards look green.
- Signed URLs pasted into external tickets/logs outside inventories.

### 16.3. Common False Positives

- Intentionally public content with valid approvals and labels.
- Resource grants blocked by effective higher-level denies.
- Approved synthetic test objects exposed in scoped sandboxes.
- Revoked links triggering alerts from delayed historical events.
- Sensors misclassifying "org-wide" grants as anonymous Internet.
- Approved named external recipients flagged as unapproved public sharing.
- Misread inheritance models on shared drives.

### 16.4. Never Cut Coverage to Lower False Positives

Reduce noise via classification, effective access checks, approvals, metadata, and deduplication—never by turning off bucket scans or webhooks. Engines should mark missing context as **unknown/needs review**, never safe.

## 17. Risk-Based Containment and Auto-Remediation

### 17.1. "Auto-Private Everything" Causes Outages

Public websites and product catalogs require public buckets/CDNs. If a detector blindly flips public buckets private without checking edges/approvals, outages follow. Conversely, a confidential customer export readable anonymously warrants rapid containment.

### 17.2. Reference Response Tiers

| Risk / Context | Suitable Action | Condition |
|---|---|---|
| Approved public catalog | Monitor and check versions/labels | Active approval scope |
| Unknown label, anyone-link | Alert, restrict once authorized | Owner, safety/purpose review |
| Confidential doc with anyone-link | Revoke permission within exact scope | Authorized action, avoids shared tenant outage |
| Public credentials in repo | Revoke/rotate tokens, restrict affected sources | Verify token scope, coordinate incident |
| Public write on storage | Restrict write permissions/contain | Check dependencies first |
| Public CDN path to customer object | Deny edge path/invalidate cache if authorized | Verify both CDN and origin |
| Valid external share past expiry | Revoke expired grant | Approved policy and version |
| Broad account-wide public policy | Assess blast radius, stage remediation | Avoid breaking legitimate public services |

### 17.3. Target and Version Guards Are Mandatory

An alert triggered on object version V2 may arrive after the owner remediated V3. Remediators must inspect **current effective state**, account/tenant scope, exceptions, and resource version prior to mutating anything—never apply stale alerts after ownership or purpose shifts.

### 17.4. Revoking Access Differs from Deleting Data

Containment for public sharing usually means **revoking or restricting access**, not deleting assets. Blind deletion destroys forensic evidence, retention records, or needed business files; data deletion requires separate lifecycle/hold/retention authorization. Exposed secrets require immediate **rotation/revocation** per incident policy even after links are removed.

### 17.5. Post-Remediation Verification

~~~text
classify and authorize action
  -> resolve exact resource and current effective access
  -> check lock/hold, approved public use, dependencies
  -> make scoped change with expected version if supported
  -> verify new effective audience across relevant paths
  -> review CDN/cache/replica and known downloads
  -> record observed state, exceptions, remaining copies
~~~

API acceptance of an updated ACL does not prove CDN caches, signed URLs, or downloaded exports vanished. Track verification independently per path and target.

## 18. Incident Triage: Exposure, Access, and Exfiltration Differ

### 18.1. Distinct Incident Levels

| Level | Signal | Justified Conclusion |
|---|---|---|
| **Misconfiguration** | Public permission lacking approval | Configuration/policy deviation exists |
| **Potential exposure** | Effective audience includes outsiders | Data was reachable |
| **Reachability verified** | Controlled check succeeds via authorized probe | Specific access path is readable |
| **External access observed** | Provider logs show out-of-scope requests | Recorded access occurred |
| **Download observed** | Request/bytes semantics suffice | Download behavior observed per evidence |
| **Confirmed disclosure/exfiltration** | Content/recipient evidence verified | Data reached out-of-scope recipients |

### 18.2. Never Infer Actual Access from Permission Changes Alone

A file left `anyone with link` for 4 minutes might never have been discovered—or might have been shared widely. Config logs alone settle neither. Report the **exposure window** and unknowns transparently, never claiming "nobody accessed it" when logs are absent or unreliable.

### 18.3. Never Generate Public Links or Bulk-Download Customer Data to "Test Proof"

When validating permissions metadata, avoid downloading full customer CSVs via anonymous links. Limit authorized reachability checks to **synthetic test assets or minimal HEAD/metadata probes** respecting provider semantics, without dumping data into test logs. Verify whether a `200 HEAD` reliably predicts readable `GET` bodies on that provider.

### 18.4. Classification Reflects Content and Context

Public write permissions on a test bucket pose integrity and malware-hosting risks rather than automatic PII exfiltration. Public read on customer invoices carries direct privacy impact. Combined public read/write demands evaluating confidentiality, integrity, and availability together.

### 18.5. Run Containment and Investigation in Parallel

Contain unauthorized public access where permitted while preserving scoped metadata on prior grants, timestamps, and access logs. Never delay containment just to collect raw screenshots; never wipe held evidence or underlying records out of scope.

## 19. DLP Content Signals: Detecting Sensitive Data Proportionately

### 19.1. Pairing Classification Catalogs with DLP Detectors

Detectors combine catalog labels with authorized content inspection for:
- PII contact fields (emails, phones, addresses).
- Government IDs or financial account patterns.
- Secrets, credentials, and keys in source code or artifacts.
- Free text containing customer or incident discussions.
- Structured personal records in CSV/Parquet exports.
- Linkable pseudonymous IDs, behavioral, and transactional records.
- Small-group counts, precise timestamps/geos, and rare attributes.

Absence of regex matches never proves data is harmless. **Data provenance + purpose + schema/field classification** must form the primary layer, with content scanning acting as drift verification.

### 19.2. Least-Privilege Scanning

Inspecting **permissions metadata** alone resolves audience exposure in most workflows. Where content scanning is genuinely needed to classify risk, execute inside restricted analysis workspaces using minimal sampling without duplicating full files into central logs. Audit scan reads and outputs; never ship raw PII to third-party LLM/DLP tools outside approved recipient contracts.

### 19.3. Encrypted and Unscannable Content

Password-protected or encrypted files are not automatically public-safe; exposure depends on key distribution, ciphertext sensitivity, metadata, and provenance. Mark unscannable files by source classification or `unknown_high_review`, never defaulting to "no PII found."

### 19.4. Leakage via Links and Filenames

Even without opening a file, emails or IDs embedded in filenames, folder paths, object keys, or link query strings disclose personal info. Sanitized alerts must avoid echoing raw sensitive paths, substituting opaque asset references or protected console views.

### 19.5. Hashed/Opaque Identifiers Remain Linkable

Public reports carrying hashed customer IDs alongside behavioral timelines still risk re-identification. Never treat hashing as automatic anonymization; assess approved audiences, small cohorts, linkability, and context.

## 20. Alert Routing, Ownership, and Escalation

### 20.1. Tailor Information by Recipient Role

- Data owners receive business context, asset refs, deadlines, and purpose reviews.
- Security/SOC receive severity, effective reachability, incident evidence, and blast radius.
- Privacy/Records receive data categories, personal-data impact, retention, holds, and recipients.
- Platform owners receive IAM/ACL/CDN routes and remediation constraints.
- Vendor management receives external SaaS/partner context and contractual follow-up.

Share RBAC-protected ticket/case refs; never paste raw content or bearer links into open chat channels.

### 20.2. Route to Current Asset Owners

Files change teams and workspaces, leaving stale creator metadata behind. Resolve current owners from catalogs and provider state before assignment. Route unresolved assets to a designated steward/triage queue for verification instead of blaming the last user who edited the file.

### 20.3. Alert SLAs and Deadlines

Response windows depend on sensitivity, effective audience, policies, and operational impact—never hardcode "fix every public file in X minutes" without an organizational SLA. Persist `due_at` from risk policies and escalate when owners fail to respond or containment lacks verification.

### 20.4. Escalation Model

~~~text
High-risk sharing detected
  -> on-call security triage
  -> verify current audience and classification
  -> approved scoped containment if needed
  -> owner + privacy review for potential disclosure
  -> technical reconciliation across copies/paths
  -> case closure with evidence and remaining exceptions
~~~

### 20.5. Visibility Permissions Differ from Remediation Authority

Viewing an alert does not grant a product owner cross-account IAM permissions or authority to delete Git repositories. Execute remediations strictly via scoped identities with action-specific authorization.

## 21. Evidence and Auditing Without Secondary Data Leaks

### 21.1. What Evidence Should Capture

| Field | Purpose |
|---|---|
| `alert_ref`, `case_ref` | Incident correlation |
| `asset_ref`, `resource_version` | Exact target accuracy |
| `provider/account/tenant_ref` | Scope and ownership |
| `classification_ref` | Policy-versioned sensitivity |
| `effective_audience_before/after` | Permission delta |
| `detected_at`, `changed_at`, `contained_at` | Timeline accuracy |
| `permission_source_ref` | Direct, inherited, CDN, or link path |
| `policy_rule/version` | Violation basis |
| `approved_action_ref` | Remediation authority |
| `provider_operation_ref` | API response/status |
| `verification_method` | Re-read, authorized probe, or provider record |
| `known_copy_states` | Downloads, caches, forks, replicas |
| `actual_access_evidence_state` | Observed, unobservable, or unknown |
| `evidence_protected_ref` | Isolated evidence vault reference |

### 21.2. What Must Never Enter Alerts

- Raw signed links or anyone-links holding bearer tokens.
- Full CSV exports or invoice PDFs.
- Active API tokens, cookies, private keys, or credentials.
- Customer names, emails, or ticket bodies inside chat alerts.
- Full HTTP request/response dumps, HARs, or raw SQL result sets.
- Unredacted screenshots containing sensitive data.
- Other tenants' details included "for context."

### 21.3. Illustrative Audit Event JSON

~~~json
{
  "event_type": "sharing.public_access_violation",
  "event_ref": "evt-sharing-42",
  "case_ref": "case-sharing-42",
  "asset_ref": "asset-opaque-42",
  "resource_version": "v5",
  "environment": "production",
  "tenant_scope_ref": "tenant-opaque-A",
  "classification": "confidential",
  "rule_ref": "confidential-no-anonymous-access",
  "rule_version": "v3",
  "effective_audience": "anyone_with_link",
  "permission_source": "inherited_parent_link",
  "change_detected_at": "2026-11-30T08:05:00Z",
  "decision": "unauthorized_public_sharing",
  "remediation": "revoke_public_link_request",
  "remediation_status": "pending_verification",
  "actual_external_access": "unknown",
  "evidence_ref": "protected/evidence/42",
  "raw_document_content_logged": false,
  "raw_sharing_link_logged": false
}
~~~

### 21.4. Do Not Turn the SIEM into a Raw PII Store

Provider audit logs may expose IPs, principals, URLs, or sensitive filenames. Ingest strictly what detection and investigation need, enforce tight RBAC, purpose-bound retention, masking, and hold rules, and register SIEM log retention inside the data inventory.

### 21.5. Evidence Integrity

Use protected storage, checksums, signatures, and audit provenance per policy. Remember file digests can remain linkable metadata rather than anonymous. Record timeline updates/corrections explicitly instead of silently overwriting historical evidence.

## 22. Retention, Deletion, and Copies After Revoking Permissions

### 22.1. Closing a Public Link Does Not Erase Copies

Exposed files may survive in downloads, CDN edge caches, search engine previews, browser caches, vendor backups, or screenshots. Maintain independent case states for **active permissions fixed**, **known copies assessed**, and **retention/deletion pending**.

### 22.2. Copy Layers

~~~mermaid
flowchart TD
  A["Source sensitive asset"] --> B["Public share/link"]
  B --> C["Anonymous viewer/download"]
  B --> D["CDN/search cache"]
  B --> E["External recipient/copy"]
  A --> F["Current object version"]
  F --> G["Noncurrent versions / replicas"]
  E --> H["Vendor backup/export"]
  C --> I["Browser device copy"]
~~~

### 22.3. Revoking Access When Sources Carry Legal Holds

Never delete source files or logs needed for investigations or legal holds. Instead, **restrict access** and hold safely under an owner with review dates. Conversely, never keep a file publicly accessible "because an investigation is open" when revoking public access leaves preserved evidence intact.

### 22.4. Restores and Re-Sharing Regressions

Backup restores or cloud IaC redeployments can reinstate old public ACLs/policies, and scheduled reports can regenerate CSVs into shared folders. Add **restore/change gates** and post-deploy scans; never consider a case closed while recurring publication mechanisms stay unfixed.

### 22.5. Retention of Alerts and Evidence

Alerts carry actor refs, tenant refs, and trace logs that may constitute personal data. Apply bounded TTLs/reviews, access limits, and deletion rules instead of keeping raw access logs forever "because security is important." Separate legal holds from default retention.

## 23. Automation Policy-as-Code: Detection, Prioritization, and Containment

~~~yaml
public_sharing_monitoring_policy:
  id: public-sharing-alert-v3
  version: 2026-11-30-v1
  owner: platform-security-and-data-governance

  scope:
    providers:
      - approved-object-storage
      - approved-document-collaboration
      - approved-source-control
      - approved-ci-artifact-storage
      - approved-bi-platform
      - approved-api-gateway
    environments: [production, staging, managed-development]
    include_historical_integrations: true

  data_context:
    classification_registry_ref: catalog/data-assets
    purpose_and_recipient_policy_ref: governance/approved-sharing
    classify_derivatives_and_exports: required
    unknown_classification: elevated_review
    no_raw_content_in_alert_payload: true

  detection:
    events:
      - sharing_permission_changed
      - public_link_created_or_updated
      - bucket_or_container_access_changed
      - repository_visibility_changed
      - public_embed_or_report_enabled
      - external_sharing_grant_created
      - asset_content_or_label_changed
      - owner_or_parent_permission_changed
    periodic_reconciliation: required
    inspect_inherited_permissions: true
    inspect_effective_access_not_only_acl: true
    include_cdn_and_public_routing: where_in_scope
    resource_version_guard: required
    provider_scan_failure: status_unknown_and_alert_health

  policy_rules:
    - rule_id: restricted_no_anonymous
      classification: restricted
      forbidden_audiences: [anonymous_internet, anyone_with_link]
      severity: critical_review
      auto_restrict: only_if_preapproved_and_safe
    - rule_id: confidential_no_unapproved_external
      classification: confidential
      forbidden_audiences: [anonymous_internet, anyone_with_link]
      external_sharing_requires: approved_recipient_scope
      severity: high
    - rule_id: internal_broad_access_review
      classification: internal
      forbidden_audiences: [anonymous_internet]
      org_wide_access_requires: purpose_review
      severity: medium_review

  exceptions:
    required:
      - asset_or_version_scope
      - owner
      - purpose
      - approved_audience
      - expiry_or_review_date
      - approver_ref
    no_global_unbounded_suppression: true
    recheck_on_classification_or_permission_change: true

  alert:
    include: [asset_ref, provider_ref, classification, effective_audience,
              owner_ref, rule_ref, first_observed_at, confidence,
              remediation_ref, evidence_protected_ref]
    exclude: [raw_asset_payload, raw_signed_link, raw_credentials]
    dedupe_by: [asset_ref, resource_version, effective_audience, rule_ref]
    case_state_per_target: true

  remediation:
    no_unconditional_delete: true
    validate_current_permissions_and_version: true
    verify_action_authority_and_business_dependencies: true
    prefer_scoped_restrict_or_revoke: true
    preserve_required_security_evidence: true
    verify_effective_access_after_action: true
    known_downloads_or_caches: separate_followup

  operations:
    event_and_scan_coverage_monitoring: true
    connector_health_and_last_success: required
    retention_ref: policies/sharing-alert-evidence
    incident_runbook_ref: runbooks/public-data-exposure
    false_positive_review_ref: governance/sharing-exceptions
~~~

This policy is an **illustrative DSL**, not drop-in config for AWS, SaaS apps, GitHub, or BI tools. Each adapter must translate rules to exact provider semantics and pass tests. `auto_restrict: only_if_preapproved_and_safe` states a design rule rather than replacing runtime authorization.

### 23.1. Rule Precedence

- Absence of approval never defaults to valid public sharing.
- Hard denies on restricted personal data take precedence over general exceptions.
- Version or classification shifts require re-evaluation.
- Missing metadata or scan failures produce `unknown/review`, never `allow`.
- Approved public catalogs stay protected from remediator disruption.
- Auto-remediation applies strictly to authorized actions with verified rollback/verification steps.

### 23.2. Preventing Secondary Data Creation Inside Monitoring

Monitoring engines do not need to download whole datasets to raise "confidential object now public." When content scanning is truly needed, inspect inside restricted workspaces, emitting classification signals rather than raw samples. Never ship data to external AI scanners outside recipient contracts.

## 24. Detector Pseudocode and Reconciliation Loop

### 24.1. Asset Evaluation Cycle

~~~text
function evaluatePublicSharing(assetRef, trigger):
    asset = inventory.resolve(assetRef)
    if asset.missing:
        openCoverageGap(assetRef, "ASSET_NOT_IN_CATALOG")
        return

    providerState = adapter(asset.provider).readPermissionsAndRoutes(
        resource=asset.resourceRef,
        expectedAccount=asset.accountRef,
        expectedEnvironment=asset.environment
    )

    if providerState.unknownOrIncomplete:
        markEffectiveAudienceUnknown(asset, providerState.reason)
        scheduleReconciliation(assetRef)
        return

    classification = classificationRegistry.resolve(
        source=asset.sourceRef,
        contentVersion=providerState.version,
        derivedCopyRef=asset.derivedCopyRef
    )

    if classification.unknown:
        openClassificationReview(assetRef)

    audience = effectiveAccessEvaluator.evaluate(
        providerState.directGrants,
        providerState.inheritedGrants,
        providerState.accountPolicies,
        providerState.publicRoutes,
        providerState.blockingControls,
        providerState.expiryConstraints
    )

    decision = sharingPolicy.decide(
        asset=asset,
        classification=classification,
        effectiveAudience=audience,
        approvedExceptions=approvalRegistry.activeFor(asset, providerState.version)
    )

    saveMinimalAssessment(assetRef, providerState.version, decision)

    if decision.violationOrUncertain:
        caseRef = alerts.upsertByDedupeKey(
            assetRef, providerState.version, audience, decision.ruleId
        )
        routeToOwner(caseRef, decision.ownerRef, decision.severity)
        if decision.preapprovedSafeContainment:
            remediationQueue.enqueueWithVersionGuard(caseRef, providerState.version)
~~~

This pseudocode shows abstractions, not a turnkey library. Production deployments require provider auth/ACLs, pagination, eventual consistency handling, policy validation, retries, event idempotency, and metrics.

### 24.2. Shared Engine Across Events and Scans

A `folder_public` event triggers re-evaluation across affected children. Periodic reconciliation calls the same `evaluatePublicSharing` logic to catch missed events, avoiding policy-version drift between two separate engines.

### 24.3. Reconciliation Must Not Auto-Close Missing Assets

An asset vanishing from a public view might have been moved or copied elsewhere, and HTTP 404 can stem from revoked scanner permissions or wrong workspace scope. Reconcile resource identity, action logs, copies, and provider semantics before closing.

### 24.4. Never Blindly Probe Anonymous Downloads

Live reachability probes can confirm exposure yet require explicit authorization, scoping, and zero copy leakage. For sensitive assets, prefer effective-permission evaluation or synthetic canary test URLs sharing identical routing; clearly record confidence whenever actual downloads cannot be safely probed.

## 25. SLOs, Operational Metrics, and Metric Limitations

An alerting program fails if dashboards show plenty of alerts yet cannot verify **asset coverage, detection speed, access reduction, and reporting accuracy**.

### 25.1. Metrics to Separate

| Metric | Clear Definition | Do Not Infer |
|---|---|---|
| `eligible_assets` | Assets within monitoring scope | Not every asset in the company |
| `inventory_coverage` | Assets with metadata and provider bindings | Does not prove all copies scanned |
| `effective_access_coverage` | Assets with evaluated effective permissions | Does not automatically verify API reachability |
| `classification_coverage` | Assets carrying reviewed labels | Unknown is not public |
| `event_ingestion_lag` | Delay until collector receives event | Not full end-to-end detection lag |
| `last_successful_scan_age` | Age of latest provider scan | Does not measure past unauthorized reads |
| `time_to_detect` | Time from change/evidence to alert | Change timestamp may be unavailable |
| `time_to_triage` | Time from alert to owner review | Not time to contain |
| `time_to_contain` | Time from detection to verified access reduction | Does not prove copies erased |
| `verification_completion_rate` | Cases with post-action evidence | Not all-bytes erased |
| `alert_precision` | True policy violations among reviewed alerts | Does not measure recall |
| `false_negative_findings` | Missed gaps caught in tests/incidents | Cannot measure unknown misses |
| `unauthorized_external_shares` | Out-of-policy public/external grants | Not confirmed downloads |
| `pending_copy_followups` | Unreconciled caches/exports/replicas | Not failure of active access revocation |
| `expired_exceptions` | Exceptions due for review | Not automatically breaches |
| `sensor_health` | Adapter errors, gaps, throttling | Not private asset assurance |

### 25.2. Keep Denominators Consistent

Never claim "99.9% compliance" after scanning 100 registered assets while 10,000 remain uninventoried. Publish **in-scope asset count, scanned/evaluable count, unknown count, and excluded provider types**. Keep raw customer IDs and URLs out of metric labels to prevent high cardinality and leaks.

### 25.3. Precision vs. Recall Trade-Offs

Optimizing for minimal alerts misses confidential exposures; flagging every link causes storms. Calibrate using controlled synthetic exposures, authorized historical cases, and sampling reviews. Metrics can never prove zero future leaks.

### 25.4. Distinguish Prevent, Detect, and Respond

- **Prevention:** Share of public grants blocked before taking effect.
- **Detection:** Share of synthetic exposures caught within test scope.
- **Containment:** Time to verified permission reduction/revocation.
- **Impact investigation:** Confirmed assessment of actual access and copies.
- **Governance:** Tracking exceptions, owners, retention, and policy drift.

A prevention gate blocking a public link while still logging an audit alert represents healthy defense-in-depth, not two breaches.

## 26. Public Sharing Alert Test Matrix

### 26.1. Effective Audience, Approvals, and Classification Tests

| Test | Scenario | Expected Result |
|---|---|---|
| Intended public catalog | Asset labeled public, valid versioned approval | No incident; monitor |
| Confidential anyone-link | Support export opens anyone link | High alert |
| Restricted anonymous object | DB dump has effective anonymous read | Critical triage |
| Internal org-wide | Entire organization granted read | Purpose review, not mislabeled anonymous |
| External named recipient | Approved partner | Scoped exception |
| External domain grant | Unapproved partner domain grant | Broad external alert |
| Unknown classification | Anonymous object missing from catalog | Elevated review |
| Classification escalated | Public asset shifts public → confidential | Re-evaluate and alert |
| Content changed | Catalog file overwritten with PII | Alert despite unchanged ACL |
| Exception expired | Public link stays active | Re-evaluate/alert |
| Exception wrong version | V1 approved, object now V2 | Old approval ignored |
| Approval wrong tenant | Tenant B uses Tenant A exception | Deny/alert |
| Approval wrong action | Approved viewer yet shared editor | Alert |
| Inherited folder permission | File direct ACL private, parent public | Effective-access alert |
| New child in public parent | File uploaded to anyone-link folder | Alert if sensitive |
| Global public block effective | Resource grant overridden by effective deny | Accurate label; no false confirmed reachability |
| Public CDN path | Private storage, public edge | Alert per audience/purpose |
| Signed URL within TTL | Valid bearer download link | Risk scored by token/recipient/expiry |
| Expired signed URL | Token no longer usable | Do not report current active access |
| Unlisted public URL | Not search-indexed | Access risk still detected |
| Private file with public CDN cache | Origin locked, edge cached copy remains | Pending copy remediation |
| File renamed | `secret.csv` → `public.csv` | Classification unchanged by rename |
| Rare aggregate | Dashboard cell covers 1 record | Privacy review |
| Stable hashed identifiers | Anonymous report remains linkable | Not classified anonymous |

### 26.2. Event Pipeline and Scan Tests

| Test | Scenario | Expected Result |
|---|---|---|
| Valid permission event | Signed/verified provider event | Ingest and evaluate |
| Forged webhook | Invalid signature/origin | Reject |
| Wrong workspace | Event from external account | Reject/mapping review |
| Duplicate event | Provider replays event | Idempotent alert |
| Out-of-order | Old public event arrives after private fix | Resource version guard blocks reopen |
| Missed event | Collector down 30 minutes | Periodic scan catches drift |
| API quota | Provider rate-limits scanner | Backoff + coverage health alert |
| Provider outage | Permission API unreachable | Unknown, never safe |
| Partial pagination | Multi-page asset list | Zero pages skipped |
| Permission denied | Adapter lacks audit permissions | Coverage gap alert |
| Parent ACL change | Child asset emits no event | Cascade/reconcile effective access |
| New provider account | Unregistered account appears | Discovery/onboarding trigger |
| Historical account | Offboarded account keeps assets | Inventory follow-up |
| Deleted asset event | Object returns 404 | Do not mark all copies deleted |
| Resource version race | Permissions mutate mid-scan | Re-evaluate against current state |
| Content DLP scanner failure | Encrypted object unscannable | Unknown classification review |
| Stale classification cache | Old label applied to new version | Refresh policy decision |
| Scan-only synthetic exposure | Public test object in isolated env | Alert fires within SLO |

### 26.3. Alerting, Routing, and Suppression Tests

| Test | Scenario | Expected Result |
|---|---|---|
| Missing owner | Unowned asset exposed | Routed to triage steward |
| Dedupe same issue | 10 events for one shared link | Single active case preserving evidence |
| Reopened permission | Private then re-opened public | New or reopened incident |
| Public folder with 1,000 files | Parent share opens | Grouped parent case + sensitive children |
| False-positive approval | Approved public doc | Scoped suppression only |
| Unbounded exception | Rule disabled forever | Governance check fails |
| Expired exception | Approval lapsed | Alert/review resumes |
| Severity alignment | Restricted vs. internal exposure | Distinct priorities |
| Low-confidence reachability | Grant paired with higher-level deny | Do not claim confirmed public |
| Missing access logs | Actual downloads unknown | Never claim zero downloads |
| Raw token in alert payload | Signed URL leaked into notification | Test fails, redact |
| Cross-tenant alert access | Tenant A accesses Case B | Denied |
| Actor is service account | Automation performed share | No human misattribution |
| Exposed console link | Protected console URL unauthenticated | Test fails |

### 26.4. Auto-Remediation and Copy Tests

| Test | Scenario | Expected Result |
|---|---|---|
| Scoped revoke | Confidential anyone-link with approval | Permission cleanly removed |
| Wrong account/resource | Alert target mismatch | Denied |
| Stale alert | Object changed owner/version | Blind mutation blocked |
| Business public site | Active public approval | Never auto-privated |
| Active legal hold | Sensitive evidence under hold | Access restricted, content preserved |
| Read-only responder | Identity lacks mutation rights | Escalates without admin bypass |
| Provider delete returns 202 | Async operation | Remains unverified pending readback |
| Permission revoke succeeds | Provider ACKs | Re-read effective access |
| Inherited permission remains | File ACL cleared, parent still public | Incident remains open |
| CDN cache remains | Origin private, edge copy persists | Copy-specific follow-up |
| Git secret | Secret exposed in Git history | Rotate key and check forks/history |
| Versioned object | Latest private, prior version public | Audit all scoped versions |
| Downloaded external CSV | Link revoked | Recipient copies not marked erased |
| IaC redeploy | Old public ACL restored | Re-alerts + root-cause fix |
| Backup restore | Legacy public config restored | Restore gate and post-restore scan |
| Monitoring policy outage | Engine fails to load rules | Fail safe / emit coverage alert |
| Partial remediation | Public read cleared, public write stays | Marked explicit partial |
| Multi-tenant shared bucket | Auto-privating whole bucket breaks tenants | Granular action/review |
| Duplicate remediation | Replayed queue message | Idempotent per target/version |
| Incident evidence | Auto-delete prior to hold check | Prohibited |
| Closed with unknown copies | Case marks all clear prematurely | Fails closure semantics check |

### 26.5. Synthetic Test Fixture

~~~yaml
public_sharing_test_fixture:
  environment: isolated-security-test
  provider_ref: fake-object-and-collaboration-provider
  policy_ref: public-sharing-alert-v3

  assets:
    - asset_ref: ASSET-TEST-CONFIDENTIAL-A
      tenant_ref: TENANT-TEST-A
      classification: confidential
      source_marker: SYNTHETIC_CONTACT_DATA
      permission: anyone_with_link
      approval_ref: none
    - asset_ref: ASSET-TEST-CATALOG
      classification: public
      permission: anonymous_read
      approval_ref: valid-public-catalog-v1
    - asset_ref: ASSET-TEST-CHILD
      classification: restricted
      direct_permission: restricted
      inherited_permission: anonymous_read
      parent_ref: PARENT-TEST-PUBLIC
    - asset_ref: ASSET-TEST-EDGE
      classification: confidential
      origin_permission: private
      cdn_route: public
    - asset_ref: ASSET-TEST-UNKNOWN
      classification: unknown
      permission_api: unavailable

  expected:
    confidential_a: high_alert
    catalog: no_incident
    inherited_child: critical_review
    edge: high_alert
    unknown: coverage_review
    raw_synthetic_marker_in_alert: false
    raw_public_link_in_log: false
    actual_external_access_claim_without_evidence: false
    remediation_does_not_delete_source_data: true
~~~

Use inert synthetic content/credentials inside **organization-controlled test accounts**—never "test public detection" using live customer production data.

## 27. Cloud/SaaS-Specific Verification Checklist

### 27.1. Object Storage

- Resolve account/project, region, bucket/container, and object/version.
- Check resource ACLs, bucket policies, inherited IAM, and blocking controls.
- Inspect static hosting, edge/CDN routes, proxy endpoints, and signed links.
- Review object copies, replicas, lifecycles, and exported downloads.
- Re-read effective audience post-remediation.
- Never equate permission revocation with physical deletion.

### 27.2. Collaboration SaaS

- Check file, parent folder, shared drive, and site permissions.
- Separate named users, external domains, org-wide, anyone-links, and web embeds.
- Verify share token expirations and audience semantics without logging raw URLs.
- Inspect user/group memberships, inheritance chains, and external guests.
- Track downloaded copies, sync clients, and resharing where observable.
- Report gaps in provider permissions API access.

### 27.3. Source Control / CI

- Check repository visibility, branches, tags, commit history, forks, and mirrors.
- Scan for secrets/fixtures in commits, artifacts, release assets, and CI logs.
- Rotate/revoke live credentials—never stop at editing HEAD.
- Check repository purpose/owner before auto-privating public SDKs.
- Inspect CI artifacts and downstream package/container registries.

### 27.4. API / BI

- Verify authentication/authorization, tenant isolation, anonymous routes, and public embeds/guests.
- Inspect field projections, drill-through features, exports, query params, and caching headers.
- Separate purpose-approved public aggregates from row-level PII leaks.
- Validate via synthetic resources and authorized probes rather than live data scraping.
- Verify alignment across CDN/gateway routes and direct-backend paths.

### 27.5. Monitoring Vendors

External DLP/CSPM/CASB/SaaS scanners receive metadata, filenames, content samples, or copies. Evaluate DPAs, data minimization, retention, subprocessors, regions, and evidence access—never leak confidential data to unapproved recipients in the name of monitoring.

## 28. Case Study: Detecting Public Sharing in a Multi-Tenant Commerce Platform

### 28.1. Background

A commerce platform serves tenants A/B across customer apps, support SaaS, BI, object storage, Git repos, CI/CD, CDNs, and external delivery partners. Policy mandates that `confidential/restricted` customer data must never be exposed to the anonymous Internet, and external partner shares require explicit approvals, scope, and retention.

~~~mermaid
flowchart TD
  A["Customer and order sources"] --> B["Support CSV exports"]
  A --> C["BI dashboards"]
  A --> D["Invoice PDFs / object store"]
  B --> E["Collaboration SaaS folder"]
  C --> F["Public embed/guest link"]
  D --> G["CDN / signed links"]
  H["Developer repository"] --> I["CI artifacts / logs"]
  E --> J["External recipient copies"]
  G --> K["Browser / cache copies"]
  L["Monitoring events"] --> M["Effective-access evaluator"]
  N["Data catalog + approved audiences"] --> M
  E --> L
  F --> L
  G --> L
  I --> L
  M --> O["Risk & case management"]
~~~

### 28.2. Twelve Scenarios

**A — Anyone-link on a parent folder:** `customer_support_export.csv` limits direct permissions to support staff, yet its parent folder enables `anyone_with_link` for onboarding docs.

**B — New file uploaded to an already-public folder:** A week later, a developer uploads a new sensitive CSV. No `"permission changed"` event fires on the newly uploaded file.

**C — Private bucket, public CDN:** Invoice objects stay locked in storage, yet a CDN route lacks matching request authorization checks.

**D — Signed URL pasted into a ticket:** An expiring URL for an individual report is pasted into an external vendor helpdesk ticket.

**E — Public dashboard drill-through:** A sales aggregate BI report is approved public, yet "download underlying rows" exposes transaction-level customer IDs.

**F — Repository flipped public:** A previously private repo carrying an old prod-derived fixture and live credential in Git history becomes public.

**G — Missing access logs:** Monitoring detects an exposed confidential object, yet missing provider logs prevent knowing who accessed it.

**H — False positive ignoring higher-level deny:** A bucket ACL permits public read while the account-level public-access block stops anonymous reads; a naive ACL check cries "confirmed leak."

**I — Owner publishes an approved catalog:** Marketing validly publishes a product catalog, yet an aggressive remediator prepares to private the whole parent bucket.

**J — Cross-tenant leakage:** Tenant A's service account shares a file containing both A and B rows due to a missing tenant filter in the export query.

**K — AI/DLP scanner ingests raw copies:** A monitoring integration uploads entire sensitive CSVs to an unreviewed third-party scanner for email detection.

**L — Restore regression:** Post-containment, an IaC rollback reintroduces the old public bucket policy, reopening child file access.

### 28.3. Practice Tasks

1. Map asset, source label, purpose, and approved audience across A–L.
2. Build a table comparing direct vs. inherited vs. CDN/public API effective access.
3. For A/B, design detection triggered by both parent ACL changes and child uploads.
4. For C, explain why a private origin fails to keep a CDN path private.
5. For D, separate bearer-link exposure from observed external downloads.
6. For E, propose output classification checks and drill-through/export controls.
7. For F, design an incident plan covering secret rotation, Git history, and forks.
8. For G, draft accurate reporting language when actual access is unknown.
9. For H, distinguish configured grants from effective reachability.
10. For I, design version/exception guards protecting valid public catalogs.
11. For J, specify tenant/row scope guards in exports and alerts.
12. For K, select scanner content-minimization controls.
13. For L, design periodic reconciliation and IaC policy gates.
14. Construct an alert JSON holding owner, classification, audience, evidence ref, and status.
15. Author policy YAML covering restricted, confidential, and public assets.
16. Design safe auto-remediation workflows avoiding business outages.
17. Write at least 25 positive/negative tests.
18. List artifacts lingering after public permissions are revoked.
19. Define `first_observed_at` vs. `contained_at` and true exposure windows.
20. Write a concise brief for privacy/security without overclaiming exfiltration.

### 28.4. Reference Resolution Matrix

| Case | Signal & Assessment | Priority Action |
|---|---|---|
| A | Out-of-purpose inherited anyone-link | Re-evaluate child, revoke scoped grant |
| B | New upload into existing public parent | Upload/classification event + scan |
| C | CDN public despite private origin | Edge authorization containment |
| D | Bearer URL shared externally | Revoke/expire link, assess recipients/access |
| E | Public aggregate with raw drill-through | Block underlying export, review report |
| F | Secrets and fixtures in history | Rotate keys, review public forks/copies |
| G | Exposure possible, access unknown | Withhold zero-download claim |
| H | Grant blocked by effective deny | Downgrade reachability claim, review config |
| I | Intended public asset | Keep approved share; block unsafe auto-private |
| J | Mixed-tenant export | Contain, audit actual scope and access |
| K | Monitoring created new external copy | Halt DLP uploads, enforce recipient governance |
| L | IaC reverted policy | Fix IaC source + re-verify |

### 28.5. Illustrative Case Report

~~~yaml
public_sharing_case_summary:
  case_ref: CASE-PUBLIC-SHARING-42
  asset_ref: ASSET-SUPPORT-EXPORT-A
  source_ref: customer-support-data
  tenant_scope_ref: TENANT-TEST-A
  classification: confidential
  affected_surface: collaboration_file
  effective_audience_before: anyone_with_link
  permission_source: inherited_parent_folder
  detection_method:
    - provider_permission_event
    - effective_access_reconciliation
  evidence:
    public_access_configured: true
    controlled_reachability_verified: not_performed_for_sensitive_data
    external_download_observed: unknown
    permission_change_time: provider_reported
  remediation:
    approved_action: revoke_parent_anyone_link
    provider_action: acknowledged
    effective_audience_after: approved_support_group
    verification_state: passed_for_current_permissions
  copies:
    known_downloads: unknown
    vendor_cache: review_required
    backups: governed_by_storage_retention
  state: active_access_contained_copy_review_pending
  owner_ref: data-protection-and-platform-team
  evidence_protected_ref: protected/evidence/42
  no_raw_export_in_case: true
~~~

This conclusion **neither claims all copies vanished** nor asserts third parties downloaded data without supporting evidence.

## 29. Public Sharing Alert Response Runbook

### 29.1. Step 1 — Rapid Triage and Signal Verification

Verify resource/account/tenant, current classification, owner, effective audience, and permission source. Separate config changes, effective permissions, and actual access. When adapters fail, never auto-close—open a coverage gap and trigger retry/escalation.

### 29.2. Step 2 — Authorized Containment

- Revoke out-of-policy public links or external grants where permitted.
- For object storage/CDNs, restrict exact edge/origin routes and stale caches.
- For exposed repo secrets, rotate/revoke credentials per incident policy.
- For shared folders, evaluate impact on legitimate public assets.
- Never wipe source data, DR snapshots, or held forensic evidence.
- Use scoped remediation identities instead of broad root/superuser bypasses.

### 29.3. Step 3 — Scope and Impact Estimation

Check source labels, data categories, estimated record counts, tenant boundaries, duration, and available logs. If exposure start is unknown, state **earliest known / first observed** alongside uncertainty bounds. Never assert exfiltration from permissions alone.

### 29.4. Step 4 — Copy and Recipient Reconciliation

Check known downloads, repo forks, CDN caches, signed links, vendor exports, object versions/replicas, and backups. Assign owners and pending statuses to unverified targets without pulling raw datasets into case tools.

### 29.5. Step 5 — Root Cause and Regression Prevention

- Why wasn't the asset classified before sharing?
- Why was the parent folder public or IAM overly broad?
- Were approvals missing, exceptions expired, or contents overwritten?
- Does the gateway/API harbor an authorization gap?
- Were audit events dropped or scan coverage missing?
- Can IaC deploys or restores reinstate public policies?
- Did detection confuse effective denies with confirmed reachability?
- Did auto-remediation cause outages or unintended deletions?
- What needs fixing—templates, deployment gates, DLP, CI artifact policies, or training?

### 29.6. Step 6 — Honest Case Closure

~~~text
signal detected
  -> verify resource, ownership, classification, effective access
  -> contain unauthorized audience under approved authority
  -> verify current access on each relevant path
  -> assess observed access and known copies
  -> document residual uncertainties/retention exceptions
  -> fix root cause and add regression tests
  -> close active-exposure phase, track remaining copy tasks
~~~

An incident can transition to `ACCESS_CONTAINED` while remaining `COPY_RECONCILIATION_PENDING`. Report timelines, categories, verified permission deltas, and remaining uncertainties—never simply `"fixed"`.

### 29.7. Risk-Aligned Coordination

Do not route approved product catalogs and leaked restricted DB dumps identically. Sensitive assets or exposed secrets reachable externally demand rapid containment per organizational policy with Security, Privacy, and Legal alignment.

## 30. Common Pitfalls in Public Sharing Monitoring

| Pitfall | Impact | Remedy |
|---|---|---|
| Treating `public` as one boolean | Confuses anyone-link, external, and org-wide | Effective audience taxonomy |
| Inspecting file ACLs alone | Misses inherited permissions | Parent/group permission graph |
| Private bucket = non-public data | CDN/static routes still serve publicly | Edge/origin path checks |
| Grant = confirmed download | Overstates incident claims | Separate exposure from access evidence |
| Missing logs = nobody read it | Unsubstantiated conclusions | Explicit `unknown` access state |
| Unguessable URL = private | Links leak via logs/forwards | Bearer capability and recipient review |
| Signed URL expired = no leak | Downloads may have happened pre-expiry | Exposure window and copy tracking |
| All external sharing is illegal | False positives break business | Approved recipient contracts |
| All public assets are incidents | Alert storms | Purpose/approval/version checks |
| Turning off rules due to noise | Blind spots | Better labeling, dedupe, scoped suppression |
| Suppressing rules permanently | New regressions go unseen | Time-bounded, scoped exceptions |
| Not scanning uploads to public folders | Missed inherited exposures | Content events + reconciliation |
| Relying solely on cloud events | Dropped/delayed events missed | Periodic reconciliation scans |
| Failing connector returns empty = safe | Silent false negatives | Unknown/health alerts |
| No regex match = safe | Misses pseudonymous/hidden data | Provenance and catalog classification |
| Inferring sensitivity from filenames | Wrong classification | Content/source lineage |
| Hashed IDs are anonymous | Re-identification risk | Linkability checks |
| Uploading full files to SIEM to scan | Creates secondary PII warehouse | Metadata-first, scoped workspace scans |
| Putting signed URLs in alerts | Amplifies exposure | Protected resource refs |
| Attaching raw screenshots to tickets | Spreads PII across chat/tickets | Minimal metadata evidence |
| Auto-deleting exposed files | Destroys data/evidence | Contain permissions; handle deletion separately |
| Auto-privating entire buckets | Breaks public catalogs | Dependency/approval guards |
| Scanning only latest object version | Old versions stay public | Version-aware inventory |
| Removing file ACL while parent stays public | False remediation | Verify effective audience |
| Ignoring CDN caches | Stale public edge copies stay live | Edge cache invalidation/follow-up |
| Only removing Git secret from HEAD | History/forks remain exposed | Rotate keys and assess copies |
| Forgetting credential rotation | Tokens remain valid post-revoke | Rotate/revoke exposed secrets |
| Blaming event actor for intent | Unfair attribution | Review audit provenance/tickets |
| Closing parent case clears all copies | False closure | Per-target state tracking |
| Ignoring monitoring evidence retention | SIEM keeps PII indefinitely | Bounded evidence lifecycle |
| Never testing IaC rollbacks | Public ACLs get redeployed | Change/restore gates |
| Tracking alert counts only | Ignores coverage and speed | Clear SLOs and denominators |
| Skipping tenant isolation checks | Cross-tenant alert/remediation leaks | Tenant-scoped positive/negative tests |
| Treating all-authenticated as Internet | Misclassification | Audience semantics |
| Treating HTTP HEAD 200 as full proof | Protocol/path mismatch | Accurate verification probes |

## 31. Public Sharing Alert Implementation Checklist

### 31.1. Inventory and Policy

- [ ] Maintain an asset catalog spanning sources, derived copies, and recipients.
- [ ] Track classification, purpose, owner, and tenant/environment per asset.
- [ ] Map effective audiences across every permission and sharing mechanism.
- [ ] Separate anonymous, anyone-link, org-wide, external-domain, and named recipients.
- [ ] Require approvals/exceptions scoped by asset, version, purpose, action, and review date.
- [ ] Cover object versions, replicas, parent folders, and public CDN/API routes.
- [ ] Never classify solely from filename or a single `public=true` flag.
- [ ] Inspect PII, credentials, free text, stable IDs, and small-group reports.
- [ ] Never mark pseudonymized/hashed outputs anonymous without risk review.

### 31.2. Detection and System Health

- [ ] Capture provider events for permission, link, and repo visibility changes.
- [ ] Authenticate webhook origins/signatures with replay protection.
- [ ] Run periodic reconciliation with version-aware evaluation.
- [ ] Compute effective access rather than direct ACLs alone.
- [ ] Cover inherited grants, CDNs/static websites, public BI embeds, and APIs.
- [ ] Monitor content/classification mutations on already-public assets.
- [ ] Scan newly uploaded children inside already-public parent folders.
- [ ] Cover all cloud accounts, regions, SaaS workspaces, and legacy integrations.
- [ ] Surface sensor outages and API throttling via `unknown`/coverage alerts.
- [ ] Enforce least privilege on content scanners without copying raw files out of scope.
- [ ] Exercise detection latency and misses with synthetic canary exposures.
- [ ] Apply deduplication, time-bounded suppression, and parent-folder incident grouping.
- [ ] Exclude raw signed links, tokens, and customer payloads from alert schemas.

### 31.3. Triage and Containment

- [ ] Include owner, rule, asset ref, effective audience, confidence, and next action in alerts.
- [ ] Score severity by classification, scope, reachability, approval, and blast radius.
- [ ] Never infer actual reads or exfiltration from permissions alone.
- [ ] Accurately distinguish approved public catalogs from unauthorized shares.
- [ ] Run least-privileged remediation accounts with target/version guards.
- [ ] Gate auto-remediation behind approvals and public-service safety checks.
- [ ] Prefer revoking/restricting permissions first; run data deletion separately.
- [ ] Rotate/revoke exposed credentials per incident policy.
- [ ] Re-verify effective access across every relevant route after fixes.
- [ ] Keep incidents open if inherited grants or CDN routes stay public.
- [ ] Inventory and follow up on downloads, caches, forks, and vendor copies.
- [ ] Preserve evidence and legally held data safely.
- [ ] Assign escalation and owners to `unknown`/pending copy tasks.

### 31.4. QA, Auditing, and Lifecycle

- [ ] Test anonymous, anyone-link, external, and org-wide modes per provider semantics.
- [ ] Test resource ACLs blocked by higher-level effective denies.
- [ ] Test private origins backed by public CDN routes.
- [ ] Test parent-folder inheritance and newly uploaded child files.
- [ ] Test repo visibility flips, Git history, and CI artifact exposure.
- [ ] Test BI public embeds, drill-through, and raw underlying exports.
- [ ] Test spoofed events, duplicates, out-of-order deliveries, and stale versions.
- [ ] Test wrong tenant/account/region isolation in sensors and remediators.
- [ ] Test classification escalation and content overwrites without ACL changes.
- [ ] Test async provider API mutations and post-action readbacks.
- [ ] Test IaC rollbacks, restores, and scheduled exports re-exposing permissions.
- [ ] Keep evidence metadata-only, RBAC-protected, tamper-evident, and retention-bound.
- [ ] Publish metrics with honest denominators, unknown counts, and detection/containment lag.
- [ ] Separate configured exposure, verified reachability, and observed access/downloads in reports.
- [ ] Trigger change reviews on provider API, DLP rule, sharing policy, or label updates.
- [ ] Maintain clear runbooks, privacy/security escalation, and closure definitions.

## 32. Summary: Effective Alerts Tie Directly to Real Access and Protected Data

**Public sharing alerts** uncover when data reaches a wider audience than intended or authorized. Doing this reliably demands **data inventories and classification**, **multi-layer effective-access evaluation**, **real-time events paired with periodic reconciliation**, **risk-calibrated severity**, and **guarded containment**.

~~~text
Data inventory + classification + purpose
  -> approved audience and sharing exception
  -> cloud/SaaS/repo/API events + periodic reconciliation
  -> effective access and content-risk evaluation
  -> scoped alert with owner, confidence, minimal evidence
  -> authorized containment and post-action verification
  -> access/copy/retention assessment
  -> root-cause correction, regression tests and truthful report
~~~

**Key Principle:** **An open permission does not prove anyone read the data**, and **revoking permissions does not wipe copies already distributed**. Conversely, an asset absent from scan findings does not guarantee safety if connectors, catalogs, or labels lack coverage. Trustworthy architectures explicitly track **what is verified, what remains unknown, and who owns the remaining gaps**, safeguarding sensitive records without breaking legitimate public publications.
