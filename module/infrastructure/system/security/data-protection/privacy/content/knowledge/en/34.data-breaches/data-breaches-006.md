# Determining the scope of affected data subjects in a data incident

> **Chapter:** Data Incidents and Breaches  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose definition, data minimization, and transparent notice to exercising data subject rights, Privacy by Design, sharing governance, retention, data deletion, and privacy impact assessments.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain who **affected data subjects** are and why record counts, account counts, file counts, or access counts do not equal the number of affected individuals.
2. Organize a verifiable investigation to determine **which data, belonging to whom, in which systems, and affected during which timeframe**.
3. Distinguish among **confirmed affected, potentially affected, undetermined due to insufficient basis, and excluded by evidence**.
4. Combine access evidence, data versions, cross-table relationships, copies, data processors, and logs to build a controlled subject list.
5. Deduplicate individuals, handle missing mappings, estimate scope with explicit assumptions, and update conclusions as new evidence emerges.
6. Protect data during the investigation and hand off sufficiently reliable results for risk assessment, notification decisions, remediation, and post-incident review.

## 2. What is the "scope of affected data subjects" actually?

A data incident can involve the **confidentiality**, **integrity**, or **availability** of personal data:

- **Confidentiality:** Unauthorized parties are able to access, view, copy, or receive personal data.
- **Integrity:** Personal data is altered, deleted, miswritten, or rendered untrustworthy.
- **Availability:** Data cannot be accessed or used in time, potentially disrupting an individual's rights or essential services.

Under the GDPR, the definition of *personal data breach* in Article 4(12) encompasses a breach of security leading to the accidental or unlawful destruction, loss, alteration, unauthorized disclosure of, or access to, personal data transmitted, stored, or otherwise processed. **Proof that a file was downloaded is not required before starting an impact risk assessment.** Local laws and notification duties may apply different criteria; verify the applicable legal jurisdiction.

**Scope of affected data subjects** is the set of individuals whose associated personal data has been, or based on available evidence may have been, impacted by a specific incident scenario. This conclusion always carries **timestamps, system scope, data categories, assumptions, and a confidence level**.

Fictitious example: a storage repository holds 50,000 files. That does **not** mean 50,000 people were affected, because one person may have multiple files, one file may contain multiple people's details, some files are duplicates, and some files may lie outside the resources impacted by the incident.

### 2.1. Counting units must be defined upfront

| Unit | Example | Why it must not be confused with "affected individuals" |
|---|---|---|
| **Record** | Transaction row, event row | One person has many rows; one row may contain multiple people's details |
| **Account** | Customer or app account | One person has multiple accounts; shared accounts may tie to multiple people |
| **File** | Invoice, profile, photo, backup | One file holds many people or many duplicates for one person |
| **Device/session** | Phone, session, cookie | May be shared or rotated; insufficient alone to identify an individual |
| **Data subject** | Individual whose associated data is impacted | The target unit to determine; may include customers, employees, and third parties |
| **Access event** | API read request, database query | Does not immediately tell the number of records or unique individuals |

**Root question:** *Which individuals have data within the impact zone?* Distinguish this question from *how many records were retrieved* and *which exact records were proven viewed by an attacker*.

## 3. Starting from incident definition and impact window

Before querying data, the response team must describe the **known boundaries** of the incident.

Example: an access key to a storage bucket was exposed from 09:10 to 11:40 UTC, yet reliable logs exist only from 09:30 onward. Never automatically treat the entire period before 09:30 as safe; any log-gap interval must be recorded as **unknown**.

Initial investigation table:

| Attribute | Questions to clarify | Suggested evidence |
|---|---|---|
| **Timeframe** | When did the vulnerability or anomalous access start/end? | Audit logs, IAM changes, deployments, key rotations, config snapshots |
| **Resource boundary** | Which buckets, databases, APIs, tenants, tables, collections, or regions? | Resource catalogs, ACLs, network policies, inventories, snapshots |
| **Incident mechanism** | Unauthorized read, mis-sharing, malware, data tampering, lost key, or loss of access? | Access events, security reports, forensic findings, alerts |
| **Usable permissions** | What could the accessing actor list, read, download, modify, or delete? | Policies at incident time, role permissions, keys, and scopes |
| **Data inside impact zone** | Which PII categories, whose, and as of which version? | Data catalogs, data classifications, schemas, manifests, backups |
| **Evidence completeness** | Are logs missing, deleted, sampled, clock-skewed, or altered? | Logging policies, integrity checks, retention windows, cross-source reconciliation |

### 3.1. Do not confuse detection time with start time

**Detection time** is when the organization became aware of the incident. **Start time** may be earlier. **Containment/remediation time** may be later and does not automatically mean every copy or token has expired. Keep these milestones distinct in the case record.

### 3.2. Start from suspected scope, then narrow with evidence

If you cannot prove every request was logged, do not conclude "only 15 people" just because 15 access lines were found. The team can build a **candidate affected set** based on permissions and resources genuinely reachable, then evaluate which subset has confirming or excluding evidence.

Conversely, never claim all customers were affected when configurations, tenant boundaries, and manifests reliably prove a segregated system lay entirely outside the impact zone.

## 4. Five layers of scope to determine

The investigation problem can be split into five linked layers:

1. **Technical scope:** Impacted systems, services, resources, permissions, and timeframes.
2. **Data object scope:** Involved tables, files, records, object versions, snapshots, queues, or copies.
3. **Subject scope:** Individuals whose data appears in those objects, including individuals without accounts.
4. **Content scope:** Data categories that were or could be impacted; sensitivity, misuse potential, accuracy, and freshness.
5. **Outcome scope:** Confirmed list, likely list, unknown portion, excluded portion, and rationale.

~~~mermaid
flowchart TD
    A["Incident detected"] --> B["Establish time window and affected permissions"]
    B --> C["Identify systems, tenants, resources, and data versions"]
    C --> D["Build candidate record/file set from evidence"]
    D --> E["Resolve record relationships to individuals"]
    E --> F{"Mapping complete and reliable?"}
    F -->|Yes| G["Deduplicate subjects by canonical key"]
    F -->|No| H["Retain undetermined group; clarify mapping and estimate"]
    G --> I["Classify confirmed / likely / excluded"]
    H --> I
    I --> J["Assess data, impact, and notification decisions"]
    J --> K["Update with new evidence, version conclusion history"]
~~~

**Every arrow must tie to evidence or documented assumptions.** Never infer subject scope from a single table count when data spans multiple relationships or has undergone transformations.

## 5. Build a data map before counting

A business flow seemingly involving only direct customers often holds information on multiple groups of people:

- **Registrants/account holders:** account owners, service users.
- **Recipients or related parties:** delivery recipients, gift recipients, emergency contacts.
- **People appearing in content:** individuals appearing in photos, documents, or audio recordings.
- **Employees/partners:** support agents, vendors, internal staff whose names/emails appear in tickets.
- **Children or vulnerable individuals:** appearing in education, health, or family contact records.

A single invoice file may contain the buyer, delivery recipient, issuer, and partner contact. Pulling only account owners risks **missing other data subjects**.

A data-flow inventory table should include:

| Component | Data potentially held | Who is involved | Traces to inspect |
|---|---|---|---|
| Business database | Account profiles, orders, referenced entities | Customers, recipients, staff | Schemas, historical relations, audits, snapshots |
| Object storage | Attachments, profiles, photos, PDFs | Uploaders and people appearing in documents | Manifests, object versions, content classification |
| Search index | Copies for search | Multiple individuals in indexed records | Index configs, sync times, reindex history |
| Cache | Cached copies or access sessions | People whose profiles were cached | Cache scope, TTL, distributed replicas |
| Logs/traces | Account IDs, URLs, error context, IPs, requests | Users, staff, third parties | Retention, fields, sampling, access rights |
| Backups/exports | Historical archives, CSVs, ETL outputs | Subjects in each data version | Snapshot timestamps, destinations, recipients |
| Processing vendors | Analytics, customer care, email delivery, storage | People whose data was transferred | Contracts, transmitted payloads, audits, recipient confirmations |

### 5.1. Current data differs from data at incident time

An order today may have changed recipient, address, or status since the exposure. Querying **current tables** to determine who was in **last week's snapshot** can produce wrong answers. Rely on data versions, relationship history, CDC, event logs, or point-in-time snapshots whenever possible.

### 5.2. Derived data still requires assessment

OCR extracts, analytics reports, search indexes, embeddings, export files, and aggregated outputs may still contain or allow inference of personal information. Never exclude them merely because they were "processed" or lack a name column.

## 6. Divide scope into four evidence categories

Use clear phrasing to avoid making promises beyond the evidence.

| Category | Working definition | Example |
|---|---|---|
| **Confirmed affected** | Sufficiently reliable evidence that the subject's data was impacted under the incident type evaluated. | Reliable audit records unauthorized read of an object holding their data; or evidence proves their data was altered without authorization. |
| **Potentially affected** | Data lies within a potentially accessible/impacted zone, without individual-level confirmation yet. | Bucket public for a known window without complete per-file access logs. |
| **Undetermined** | Missing records, mappings, or time intervals prevent placing specific people in or out of the affected set. | Legacy files storing only phone numbers with no remaining identity mapping or missing copy manifests. |
| **Excluded by evidence** | Suitable basis proving data lay outside the impact zone. | Physically/logically isolated tenant with verified independent permissions; snapshot created after access was blocked. |

**Subtle point:** "No access evidence seen" is **not equivalent** to "excluded." Exclusion requires affirmative grounds such as permission boundaries, data creation timestamps, or resources unreachable under the verified incident mechanism.

Conclusions must carry a **version**: scope at 11:00 may differ from scope at 16:00 once vendor audit logs arrive. These categories are investigative statuses and **do not automatically replace legal definitions** of "affected" or notification thresholds.

## 7. Collecting and protecting evidence

Scoping often requires inspecting sensitive data. Uncontrolled investigation can inadvertently create a secondary PII repository.

### 7.1. Common evidence sources

- Audits from IAM, gateways, APIs, databases, storage, CDNs, and key management systems.
- Permissions, roles, policies, and network configurations at the **time of the incident**.
- Job execution logs, ETL history, queues, export manifests, and object versions.
- Snapshots, backups, CDC streams, or historical relationship maps.
- Alerting systems, EDR/SIEM, security events, vendor-provided data.
- User reports, partner notices, or evidence from data-receiving systems.

### 7.2. Evidence quality and limitations

Check: are logs complete; are system clocks synchronized; is sampling enabled; has TTL expired; could the actor who caused the incident have deleted/modified logs; did a successful request access content or only list metadata; how many records did a query return; has data changed since then?

For object storage access, **listing a bucket**, **reading metadata**, and **downloading an object** are distinct actions. Logs must be interpreted according to actual system semantics. Even a completed request may not prove every byte of content was viewed; conversely, missing logs because auditing was disabled never proves zero access.

### 7.3. Maintaining evidence integrity

Collect only what is needed, preserve originals when investigations require them, and log **timestamp, source, collector, method, and integrity checksums** if forensic procedures require them. Use an isolated analysis environment, enforce role-based access, and audit lookup/export actions. Never edit originals just for filtering convenience.

When handing off a subject list to a notification team, use approved channels, encryption, and access controls; avoid dropping PII CSVs into broad chat groups or public tickets.

## 8. Matching records to people: one record can involve multiple subjects

A common mistake is running `COUNT(*)` on a table and treating the result as the headcount. You must find **the correct data relationships at incident time**.

For example, an order may link to:

- The buyer.
- The shipping recipient (who may have no account).
- A contact person or billing representative.
- Someone mentioned in free-text notes or attached images.

Let these sets of individuals be `B`, `R`, and `C`. The number of unique individuals to compute is:

\[
N_{\text{distinct}} = |B \cup R \cup C|
\]

Do not compute \(|B| + |R| + |C|\) if people appear in multiple roles, and do not count only \(|B|\) if orders contain recipient data.

### 8.1. Canonical identifiers must be governed

Prefer a **trusted internal subject key** from an identity/data management system after verifying relationships and tenant boundaries. Across multiple systems, apply approved identity-resolution rules, handling cases where one person owns multiple accounts or multiple people share one account.

Never treat email or phone number as a sole merge key if values can be shared, recycled, or mistyped. Likewise, never treat `SHA256(email)` as anonymous or as proof that two records definitely belong to one individual.

### 8.2. Handling subjects without accounts

Shipping recipients, parents, emergency contacts, or individuals mentioned in records may lack an account ID. Record the **group lacking canonical IDs** alongside record counts and the possibility of multiple individuals per record. Merge only with proper evidence; never assume one person per phone number or address.

### 8.3. Preserving relationships at incident time

If a profile changed owners or an order changed recipients, joining against current tables may point to the wrong person. When change history exists, use `valid_from`, `valid_to`, or record versions to determine which subjects were linked **in the actual impacted snapshot**.

## 9. SQL example: building a subject set from identified objects

The template below illustrates *read-only* logic, not a query guaranteed to run unchanged on every database. Assume the following exist:

- `incident_candidate_objects(incident_id, object_id, observed_at)`: objects within inspection scope.
- `object_subject_links(object_id, subject_id, role, valid_from, valid_to)`: historical links between objects and subjects.
- `subject_id` is a canonical identifier verified within the relevant tenant/partition.

~~~sql
-- Read-only analysis pattern, executed on an authorized snapshot.
WITH links_at_incident AS (
    SELECT
        c.incident_id,
        c.object_id,
        c.observed_at,
        l.subject_id,
        l.role
    FROM incident_candidate_objects AS c
    LEFT JOIN object_subject_links AS l
      ON l.object_id = c.object_id
     AND l.valid_from <= c.observed_at
     AND (l.valid_to > c.observed_at OR l.valid_to IS NULL)
    WHERE c.incident_id = :incident_id
),
resolved AS (
    SELECT DISTINCT subject_id
    FROM links_at_incident
    WHERE subject_id IS NOT NULL
),
unresolved AS (
    SELECT DISTINCT object_id
    FROM links_at_incident
    WHERE subject_id IS NULL
)
SELECT
    (SELECT COUNT(*) FROM resolved) AS distinct_resolved_subjects,
    (SELECT COUNT(*) FROM unresolved) AS objects_needing_resolution;
~~~

**How to read the output:**

- `distinct_resolved_subjects` counts only individuals with a canonical subject key successfully mapped in the examined data and timestamp.
- `objects_needing_resolution` is the count of objects with at least one unresolved row, **not the count of unresolved people**. One object may hold multiple people or rows tied to multiple roles.
- An object may contain **both identified subjects and unmapped personal details** (such as a name inside an attachment). Therefore, having zero `NULL`s in the link table **does not prove every person in the content was identified**.
- `observed_at` must match the actually impacted version. If multiple object versions or snapshots exist, include version/manifest keys and effective timestamps.
- This pattern omits tenant authorization, unstructured content, images, files, and snapshot consistency; never print raw `subject_id` lists to logs, terminals, or broadly shared reports.

For large datasets, run on an isolated analytical replica using restricted staging tables and data-quality checks; never modify production data or open unnecessary access.

## 10. Counting unique individuals and bounding estimates

A quantitative report should separate:

- **Identified individuals:** unique subjects reliably mapped in the suspected or affected set.
- **Confirmed affected individuals:** subset with evidence meeting confirmation criteria, per incident type.
- **Potentially affected individuals:** subset covered by affected resources/permissions without per-person access confirmation.
- **Unmapped objects:** set requiring further investigation, not automatically converted into headcount.
- **Conditional lower/upper bounds:** provided only when explicit assumptions and supporting data exist; sometimes a reliable upper bound cannot be determined.

### 10.1. Numerical example with fictitious data

An order set within the suspected zone has:

- 1,200 order records.
- 730 unique mapped buyers.
- 180 unique mapped recipients.
- 45 people who are both buyers and recipients.
- 20 records missing **a** specific recipient ID; verified assumption is that each such record contains **at most one additional recipient** beyond those already counted.

For the resolved mapping set:

\[
N_{\text{resolved}} = 730 + 180 - 45 = 865
\]

If each of the 20 unresolved records holds at most one new recipient and no other unrecorded subject groups exist, the number of individuals linked to this order set **lies between 865 and 885** under those assumptions. The figure 885 is a **conditional** upper bound, not a guaranteed conclusion. If files could contain multiple people in notes/attachments, or if the relationship table is incomplete, this upper bound must no longer be used.

As for counting **who was actually impacted**, you must also evaluate which records were reachable, log completeness, and incident type. An object count alone does not prove unauthorized access occurred against every record.

### 10.2. Common quantification errors

- Summing counts across systems without deduplicating individuals.
- Using `COUNT(DISTINCT account_id)` when one person holds multiple accounts or a family profile.
- Using current data instead of data at the time of the incident.
- Dropping all rows missing a subject ID, making the report look artificially precise while undercounting.
- Reporting an unfounded upper bound on headcount inside unstructured files.
- Treating "number of HTTP 200 requests" as "number of people whose data was read."
- Treating absence of evidence in sampled logs or expired-retention windows as proof of no incident.

## 11. Multi-tenant systems, replicas, and third-party data

### 11.1. Verifying tenant boundaries

In multi-tenant systems, verify permissions and resources by **both tenant and object**. A key authorized in tenant A does not automatically access tenant B, though conclusions must rely on policies and configs at incident time.

Watch out for:

- Shared tables storing multiple tenants separated only by a `tenant_id` column.
- Shared search indexes, caches, or data lakes.
- Export/backup jobs holding broader permissions than normal API paths.
- Bugs in row-level security or application-layer filters.
- Service accounts with cross-tenant read permissions.

### 11.2. Copies and data pipelines

A record may exist in databases, caches, indexes, data warehouses, export files, and backups. When counting individuals, **deduplicate across copies**; when assessing incident surface, list **every location where copies reside**.

Do not treat an encrypted backup as carrying the same risk as a plaintext copy if keys were unaffected and encryption is verified sound; equally, do not assert "zero risk" merely because something carries an encrypted label. Inspect key status, permissions, and the incident mechanism.

### 11.3. Data processed by third parties

When an incident happens at a vendor, the organization may lack full logs or subject lists. Request the processor to supply resource scope, timestamps, data categories, manifests/object lists, and **confidence levels**; verify against data previously sent to them and permitted retained copies.

Distinguish **vendors receiving user data** from **vendors receiving aggregated reports devoid of individual-related data** based on actual inspection. Contracts and policies never replace technical evidence of transmitted data.

## 12. Integrity and availability incidents: scoping differs from leaks

Determining "who was affected" is not limited to unauthorized access investigations.

### 12.1. Corrupted or altered data

If a job mistakenly overwrites an address field, the scope covers individuals whose records were changed or risked being changed, even without external access. Determine:

- Which data version and filter criteria did the job run against?
- Are reliable transaction rollbacks or before/after audits available?
- Which records were altered; which remain unclear?
- Which downstream processes acted on wrong data to make decisions or send notices?

A corrupted address field can disrupt medication or parcel delivery, creating real harm even though no "leak" occurred.

### 12.2. Inaccessible data

If medical records, accounting data, or critical accounts lose availability, identify individuals **unable to use services or exercise rights on time**, based on data scope, outage duration, and consequences. Never simply equate affected users with those who logged in during the outage: people who did not log in may still depend on that data.

### 12.3. Multiple impact types in one incident

Ransomware can simultaneously cause loss of availability, data tampering, and suspected exfiltration. Maintain **scope per impact type**, then merge subject lists to avoid double-counting people while preserving who suffered which impact.

## 13. Prioritizing risk without distorting scope

Identify data categories in the impacted set: names, contact details, identifiers, authentication data, financial, health, children's data, travel/location history, social relationships, or inferred attributes.

| Characteristic | Why it matters |
|---|---|
| **Sensitivity and context** | An ordinary field can be highly sensitive in context, e.g., a name inside a health-support program |
| **Passwords/tokens/keys** | Account takeover or continued access risks may demand urgent protective action |
| **Children's data** | Requires assessing safety risks, guardian dependencies, and long-term consequences |
| **Identifiability** | Combinations of seemingly anonymous fields can link to auxiliary datasets |
| **Duration and recency** | Current location, active contact numbers, or fresh financial data carry different harm than stale data |
| **Exposure level** | Metadata-only view, full readability, confirmed download, or alteration mean different things |
| **Safeguards** | Truly effective encryption, uncompromised keys, revoked tokens, or redacted data can shift the assessment |
| **Personal context** | Exposed data may pose heightened risk to vulnerable individuals, though responders may not always know this |

**Never exclude someone from scope merely because their data is rated low-risk.** Scoping *whose data was impacted* and assessing *risk level to those individuals* are two related yet distinct steps.

## 14. Documenting auditable conclusions

An investigation record should let others reproduce how evidence led to the subject list, **without attaching raw personal data to broadly shared reports**.

Suggested template:

~~~yaml
incident_id: INC-DEMO-2026-014
assessment_version: 3
assessed_at_utc: "2026-11-30T08:00:00Z"
incident_window:
  earliest_plausible_utc: "2026-11-29T09:10:00Z"
  last_exposure_utc: "2026-11-29T11:40:00Z"
  evidence_gap: "Access log unavailable for first 20 minutes"
systems_in_scope:
  - "restricted-object-storage"
data_subject_groups:
  - "account holders"
  - "shipping recipients"
data_types:
  - "contact details"
  - "delivery address"
status:
  confirmed_subjects: null
  potentially_affected_resolved_subjects: 865
  unresolved_objects: 20
  conditional_total_range: "865-885, only if assumptions hold"
assumptions:
  - "Each unresolved object contains at most one additional recipient"
  - "Object-to-subject relation version matches exposed snapshot"
evidence_references:
  - "restricted://evidence/audit-manifest-01"
owner_role: "Incident response lead"
review_needed: true
~~~

**All names, IDs, timestamps, and figures in this YAML are fictitious to illustrate structure.** `confirmed_subjects: null` means no reliable confirmed number exists yet, not `0`. `conditional_total_range` must be removed or revised if assumptions no longer hold.

### 14.1. Citing sources for every conclusion

For each group or scope segment, document:

- **Conclusion:** e.g., "Group X's data may have been accessed."
- **Supporting evidence:** audits, IAM permissions, config snapshots, file manifests, or historical relation tables.
- **Gaps:** missing logs, unclassified files, pending vendor replies, snapshot-only visibility.
- **Assumptions:** 1:1 relationships, one subject per file, normalized time zones.
- **Reviewer and timestamp:** who approved the assessment and when it was updated.
- **Verification plan:** which checks will reduce remaining uncertainty.

Never paste lists of full names into summary records just to make reports "easier to read." Subject lists belong in a separately permissioned location, linked to the assessment record via controlled IDs.

## 15. Coordination across incident roles

| Role | Primary responsibilities |
|---|---|
| **Incident commander / coordinator** | Align timeline, scope, evidence requests, and conclusion versions |
| **Security / forensics team** | Assess access/impact mechanism, log reliability, exploited permissions, and technical evidence |
| **System owners and data engineers** | Identify schemas, lineage, snapshots, ETL, copies, and record-to-subject mappings |
| **Product / business owners** | Explain whose data sits in records, business effects of altered data, and off-account relationships |
| **Privacy / legal team** | Evaluate statutory obligations, data categories, risk, notifications, and subject rights |
| **Customer communications team** | Prepare secure communication channels, verify recipients, avoid secondary leaks |
| **Vendors / processors** | Supply traces, received data inventories, impact scope, and related remediation |

No single role should assert a definitive headcount from one tool alone. Reconcile across incident mechanism, datasets, and individual mappings.

## 16. Connecting to notification decisions and data subject rights

Scoping results support decisions regarding **regulators, individuals, partners, and remediation**, yet **do not automatically determine legal obligations**. Evaluate applicable law, controller/processor roles, risk levels, data categories, and statutory clocks.

For example, under the GDPR:

- **Article 33** sets out the duty to notify the supervisory authority when statutory conditions are met, with a **72-hour window from becoming aware** where applicable and justification required if delayed. Notifications may be provided in phases when full details are not yet available.
- **Article 34** governs communicating to data subjects when a breach is likely to result in a **high risk** to their rights and freedoms, subject to statutory conditions/exemptions.

These are legal examples **within GDPR's scope**, not universal deadlines across every country, incident, or organization. In Vietnam and other jurisdictions, check currently effective regulations, competent authorities, incident categories, and applicable legal guidance.

### 16.1. Do not wait for a perfect headcount to start essential actions

If exact numbers are unknown, internal reports must **clearly state knowns, estimates, and gaps**. Teams overseeing notification obligations must decide actions per statutory deadlines and available evidence, updating assessments as new proof arrives. Never stall deadlines merely waiting for a tidy final number.

### 16.2. Contact list differs from affected-person list

Some affected individuals lack a current contact address on file; conversely, one contact account may represent multiple individuals. When preparing notifications, separate:

1. **Whose data was impacted?**
2. **Who is authorized to receive the notice?** (e.g., valid guardian of a child, verified contact)
3. **Which channel avoids secondary leaks?**

Never send details of one person's data to an email address merely because it appeared near the record without verifying receipt authority.

## 17. Practical scenario: mis-shared order export

**Fictitious context:** An employee accidentally shared a reporting folder containing an order list with a broader group than intended. The system logged several file download queries, though logs for the first 20 minutes are incomplete.

### 17.1. Wrong investigation approach

Operations sees **1,200 order rows** in the file and immediately writes "1,200 customers affected"; meanwhile someone else claims only 15 customers were impacted based on 15 file-download log lines.

Both conclusions are unfounded: row count is not headcount, and 15 log lines omit the log-gap window and may reflect per-file request logs.

### 17.2. Sound investigation approach

1. **Lock down the improper sharing permissions** per response procedures, preserving evidence and recording configuration effective timestamps.
2. **Identify all files/versions** actually viewable while permissions were wrong—new exports, older exports, shared links, or copies under the same scope.
3. **Inspect contents per file type:** buyer details, recipients, addresses, notes, attachments; identify the set of subjects whose data appears in scope.
4. **Use point-in-time mappings** at export generation to combine buyers and recipients, deduplicate, and retain unmapped cases.
5. **Inspect logs and corroborating evidence** to separate confirmed-access, likely, and undetermined groups; do not exclude the 20-minute log-gap window.
6. **Evaluate data types and impact** per group, including recipients without accounts.
7. **Issue versioned reporting** with bounded numbers: mapped individuals, unresolved objects, assumptions, confirmed parts, and open verifications.
8. **Hand off assessment to privacy/legal** to decide statutory notifications and individual protection measures.
9. **Audit export and sharing workflows** to prevent recurrence; add authorization tests and alerts.

### 17.3. What should be concluded

"We identified 865 unique individuals across the potentially accessible records, plus 20 objects requiring relationship clarification" is a statement **about candidate scope** based on the example data. It does not mean "865 people definitely had their data read by outsiders." As additional evidence arrives, counts and classifications must be updated.

## 18. Testing investigation and counting quality

### 18.1. Test matrix

| Scenario | Expected outcome |
|---|---|
| One person has 10 affected transactions | Count **one individual** in unique headcount, while tracking transaction count separately |
| One order has different buyer and recipient | Both considered if both persons' data lies in the impact zone |
| One person is both buyer and recipient | Deduplicated once relationship is verified |
| A file mentions third-party people in content | Mapping not restricted solely to owner metadata |
| Record historically changed ownership | Use relationship/version at impacted time |
| Data copies exist across multiple systems | Avoid double-counting people, yet document every exposure path |
| Multi-tenant scope | Exclude tenants only with verifiable boundary evidence |
| Log-gap interval exists | Keep uncertain status; never equate "no logs" with "no access" |
| Individuals without account IDs exist | Retain unmapped segment and investigate further; never drop silently |
| Access blocked yet file remains at recipient | Scope/impact continues reflecting transferred data; blocking is not deletion |
| Bug only allowed record modification | Assess subjects whose data was altered, not only read exposure |
| Subset of records was encrypted | Verify key status and actual controls before classifying risk |

### 18.2. Verifying counting logic with synthetic data

Build a fictitious test suite:

~~~text
Record R1 -> Subject A (buyer), Subject B (recipient)
Record R2 -> Subject A (buyer), Subject A (recipient)
Record R3 -> Subject C (buyer), Subject unknown (recipient)
Record R4 -> Subject B (buyer)
~~~

The correct result for the mapped subset is **A, B, C = 3 unique individuals**, plus **1 undetermined recipient relationship**. Never report "4 people" or "5 people" without knowing whether the unknown recipient is A/B/C or a new person. If record R3 also has an attachment mentioning additional people, the unmapped indicator must reflect that unanalyzed scope.

Tests should cross-check against independent counts, time-boundary edge cases, tenant consolidation, snapshots, and query execution permissions.

### 18.3. Testing investigation process security

Verify that staff outside the response team cannot download full mapping tables; subject lists are never written into logs; temporary analysis files and exports enforce TTLs; lookup actions are audited; test notices target synthetic accounts; and erasure/preservation requests do not destroy data needed for valid investigations.

## 19. Pre-closure scoping checklist

- [ ] **Incident type** explicitly recorded: confidentiality, integrity, availability, or combined.
- [ ] Plausible start, detection, containment timestamps, and evidence gaps documented.
- [ ] Systems, tenants, permissions, resources, and data versions scoped.
- [ ] Map covers involved tables, objects, replicas, indexes, logs, backups, exports, and processors.
- [ ] **All subject groups** identified, including non-account holders and people inside content.
- [ ] Point-in-time relationships at the **impacted timestamp** used rather than current state alone.
- [ ] Trusted identity-resolution rules applied; unique individuals counted without confusing records/accounts with people.
- [ ] Unmapped records/files retained; unresolved object count explicitly reported.
- [ ] **Confirmed, likely, unknown, and excluded by evidence** separated.
- [ ] Every upper/lower bound states assumptions and limits; no false precision reported.
- [ ] Log gaps, sampling, clock skew, permissions at incident time, and evidence quality checked.
- [ ] Data categories and impacts classified across groups, including children's and sensitive data.
- [ ] Evidence and investigation lists protected via minimization, access control, and retention rules.
- [ ] Assessment versioned with approver, evidence sources, assumptions, and follow-up verification items.
- [ ] Sufficient details handed off to privacy/legal to assess notification duties within applicable timelines.
- [ ] Notification recipient list verified for receipt authority, separate from affected-person counting.
- [ ] Plan in place to update scope upon new evidence and remediate root cause.

## 20. Key takeaways

**Determining the scope of affected data subjects is the task of linking incident evidence to personal data and real people.** Answering "how many people" requires first knowing which data falls inside the impact zone, which version, how it relates to individuals, and how reliable the evidence is.

**Count unique individuals rather than rows**, preserve unknowns, state assumptions, and version your conclusions. At the same time, protect investigation lists as a new sensitive personal dataset. High-quality scoping empowers organizations to make sound response decisions, protect individuals, assess notification obligations, handle subject rights, and strengthen Privacy by Design across the entire data lifecycle.

### Guiding references

- **GDPR — Regulation (EU) 2016/679**, Article 4(12) (personal data breach), Article 33 (notification to supervisory authority), Article 34 (communication to data subjects), Articles 5 and 25 (processing principles and data protection by design): https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management:** organizational and governance framework for incident response: https://csrc.nist.gov/pubs/sp/800/61/r3/final
- **NIST SP 800-122 — Guide to Protecting the Confidentiality of Personally Identifiable Information (PII):** identifying and protecting personal information: https://doi.org/10.6028/NIST.SP.800-122
- **NIST Privacy Framework:** identifying and managing privacy risk across the data lifecycle: https://www.nist.gov/privacy-framework

These sources are for study and methodological reference. The categorization in this lesson is a practical investigative model; formal obligations, definitions, and notification milestones must be verified against laws in effect where and when an incident occurs.
