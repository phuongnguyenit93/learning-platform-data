# Public Data

## 1. What is public data?

**Public data** is data that an authorized party has approved for dissemination to the general public within a defined scope of content, version, timing, and publication channel. The fact that people outside the organization can read the exact approved data is not considered a confidentiality disclosure incident within that publication scope.

Examples may include a released product catalog, user documentation for everyone, approved announcements, open datasets, or service status information. Each example only becomes public data after its content and publication conditions have been determined. A draft of the same document may still be internal data.

In writing security requirements, the public label primarily answers the question **who is allowed to know the content**. That label does not by itself answer who is allowed to edit, publish, delete, or cause users to believe that the content comes from an official source.

A maintenance schedule announcement page may contain no secrets. However, if it is modified to direct users to a spoofed page, the impact is still significant. A configuration file published for client applications may be readable by everyone, but unauthorized modification of the file can affect the behavior of many applications.

Therefore, this lesson approaches public data as an asset that must be clearly specified: publication conditions, boundaries with unpublished data, governance permissions, integrity requirements, availability levels, and verification criteria across the development lifecycle.

## 2. Distinguishing public data from easily confused states

### 2.1. Being accessible does not mean authorized for publication

A misconfigured storage bucket, a guessable link, or a record accidentally appearing in search results is not a basis for downgrading the data classification level. If an internal document is exposed, it must still be handled according to the classification level determined from its content and an authorized decision.

Conversely, an unguessable URL path does not provide reliable confidentiality. If a draft is protected only by a long filename, access control requirements are still unmet.

| Scenario | Sufficient basis to call it public? | What needs clarification |
|---|---|---|
| Guide approved and published for everyone | Yes, within the published version scope | Who is allowed to update it, and which source is the official copy? |
| Internal file with a URL not requiring login due to misconfiguration | No | Restore access control and assess the disclosure incident |
| Draft announcement sent to a group of partners | Not automatically | What is the authorized recipient set and release time? |
| Content requiring login to serve a group of customers | Insufficient basis | Is login meant to restrict who may know, or only to manage how the service is used? |
| Aggregated dataset built from published information | Requires separate evaluation | Does combining the data create new sensitive information? |
| Source code package intended for release but containing access secrets | Must not be published as-is | Must remove secrets and handle the fact that the secrets have been exposed |

### 2.2. Public does not mean free to use in every way

Security classification, copyright, licensing terms, image usage rights, and restrictions applied to content are related but distinct matters. Allowing the general public to read does not automatically mean allowing copying, reselling, or using the data for any purpose.

Specifications should record usage conditions separately when needed. A single `public: true` field should not be used to replace all decisions about publication rights and usage rights.

### 2.3. Public is a contextual decision

The following factors can change the decision:

- **Timing:** the price of a launched product may be public, while the price of an unreleased campaign may not yet be permitted for disclosure.
- **Version:** the approved final version differs from a version containing internal comments and edit history.
- **Level of detail:** aggregate figures may be public while individual records are not published.
- **Source and channel:** an officially released file differs from an unverified copy in a test environment.
- **Recipient set:** sharing with an external group does not mean allowing dissemination to everyone.

If content may only be disclosed to a specific group, that restriction must be expressed in policy. Do not apply a public label and expect another component to infer exceptions on its own.

## 3. Evaluating confidentiality, integrity, and availability independently

Three properties are commonly examined: **confidentiality** — only authorized parties know the content, **integrity** — data is not altered without authorization, and **availability** — authorized parties can use the data when needed. For public data, the decision to let everyone read only reduces confidentiality requirements for the exact portion that has been published.

| Property | Question to ask | Examples of requirements that may arise |
|---|---|---|
| Confidentiality | Are there components not yet approved or outside the publication scope? | Block drafts, internal fields, personal data, and technical secrets from public output |
| Integrity | If content is modified, could users make wrong decisions or download malicious code? | Allow updates only through authorized release workflows; verify version and source |
| Source authenticity | Can readers distinguish the official version from a fake? | Serve via authenticated channels; protect domains, configurations, and verification mechanisms when needed |
| Availability | Which operations are affected by a publication outage? | Set appropriate service targets, redundancy, recovery, and abuse controls |
| Timeliness | What consequences can stale content cause even without tampering? | Set update deadlines, version markers, effective times, and caching policies |

Source authenticity and timeliness are listed separately to make specifications clearer. They do not mean every system must build a new cryptographic mechanism. The chosen mechanism must match how users receive and use the data.

For example, a list of decorative icons can tolerate a fairly long outage. A service status page that customers rely on during an incident may need high availability and a more independent update process. The same availability level cannot be inferred merely because both are public.

## 4. Defining the classification unit and publication boundary

### 4.1. Do not assume an entire database is public

A product record might contain the following fields:

```json
{
  "product_id": "P-101",
  "display_name": "Blue Cover Notebook",
  "description": "120-page notebook",
  "list_price": 45000,
  "currency": "VND",
  "supplier_cost": 27000,
  "internal_note": "Negotiating with supplier",
  "release_state": "draft",
  "approved_release_id": null
}
```

The name, description, and price fields may be in the list approved for publication, yet this record is still not a public release because it is in draft state. Supplier cost and internal notes do not become public simply because they are stored alongside customer-facing fields.

The classification unit may be a dataset, a document, a record, a field, or a packaged release. Choose a level granular enough to enforce. A table-level label may be too coarse; a per-value label may be too hard to operate without tooling support.

### 4.2. Use a clearly bounded public output model

Instead of returning the entire stored object and stripping a few sensitive fields, build an output model containing only the allowed fields. This makes it possible to change the internal data structure without automatically expanding published content.

Example output from an approved release:

```json
{
  "release_id": "catalog-2026-11-r3",
  "effective_from": "2026-11-20T00:00:00Z",
  "product": {
    "product_id": "P-101",
    "display_name": "Blue Cover Notebook",
    "description": "120-page notebook",
    "list_price": 45000,
    "currency": "VND"
  }
}
```

This is illustrative data, not a mandatory format. What must be controlled are the field set, approved version, effective time, and output generation source. Restricting fields alone is insufficient if the system still returns those exact fields from an unapproved draft.

### 4.3. Inspect hidden content and derived data

The inspection scope is not limited to what appears on screen. Documents may contain comments, revision history, hidden sheets, metadata, or attachments. Images may contain location information in metadata. API responses may contain debug fields even if the UI does not display them.

For aggregated data, removing names does not by itself prove that individuals cannot be identified. Small groups, rare attribute combinations, or the ability to join with other sources can expose information. Publication must be based on an assessment appropriate to the actual data, rather than merely checking whether an identifier column was removed.

The classification level of output data must be determined for that output itself. Do not assume aggregated data is always public, and do not assume every output derived from restricted data must retain the original classification level if an appropriate transformation and approval process has taken place.

## 5. Recording classification decisions for traceability

A public data record should help developers and testers determine precisely what content is allowed to cross the publication boundary.

| Field to record | Meaning for security requirements |
|---|---|
| Dataset ID and owner | Identifies the asset and who decides the publication scope |
| Publication purpose, target audience | Clarifies why the public needs access and whether other restrictions apply |
| Classification unit, field set, and exclusions | Provides the basis for output models, filters, and testing |
| Source, transformations, and publication channels | Traces from source data to APIs, files, pages, or exports |
| State, version, and effective time | Blocks publishing drafts or releasing prematurely |
| Approver and evidence | Proves the publication decision was authorized |
| Integrity, availability, and timeliness impact | Selects controls proportional to potential harm |
| Usage terms and retention period | Separates read permission from usage, storage, and disposal decisions |
| Correction, takedown, and recovery procedures | Handles incorrect content, unintended exposure, or loss of a release |
| Related requirement and test IDs | Links classification decisions to implementation evidence |

The example record below describes a decision for a hypothetical project. It is not a configuration for a specific platform:

```yaml
dataset_id: PUBLIC-PRODUCT-CATALOG
classification: public
owner: product_content_owner
classification_unit: approved_release
audience: general_public
allowed_fields:
  - product_id
  - display_name
  - description
  - list_price
  - currency
excluded_fields:
  - supplier_cost
  - internal_note
  - supplier_contact
publication:
  source: approved_catalog_snapshot
  requires_approval: true
  release_time_check: required
  channels:
    - public_catalog_api
    - public_catalog_export
impact:
  unauthorized_disclosure_of_approved_output: low
  unauthorized_modification: high
  unavailability: medium
requirements:
  - PD-01
  - PD-02
  - PD-03
  - PD-05
```

The excluded-fields list in the record helps readers understand the risk, but enforcement mechanisms should rely on an allowlist of permitted fields. If only known fields are blocked, a newly added internal field could inadvertently appear in the output after an upgrade.

Do not record secrets or restricted source data inside the classification record itself. The record may also contain internal system details, so the fact that the output dataset is public does not imply the entire classification record must be public.

## 6. Modeling the publication flow and trust boundaries

### 6.1. From source data to published version

A common flow is authoring source data, generating an access-controlled preview, approving content, creating a release package, and delivering that package to public channels.

```mermaid
flowchart LR
    S[(Source data and internal fields)] --> T[Generate output from allowed field set]
    T --> D[Access-controlled draft and preview]
    D --> R[Content review and approval]
    R --> V[Identified release with effective time]
    V --> G[Publication gate checking permissions and time]
    G --> P[(Public store or API)]
    P --> C[CDN, web pages, and export files]
    C --> U[Public readers]
    R --> L[Approval and publication log]
    G --> L
```

A CDN is a content delivery network that typically caches copies in multiple locations to serve requests faster. Having multiple copies increases serving capacity but also expands the scope that must be handled during corrections or takedowns.

The publication point is not necessarily just clicking a button in an admin interface. A preview placed in a public bucket, a directly accessible attachment, or a data export API may have already crossed the publication boundary earlier.

### 6.2. Separating read, edit, and publish permissions

| Illustrative role | Required permissions | Permissions not granted automatically |
|---|---|---|
| Public reader | Read the currently served public release | Edit content, list drafts, write to the release store |
| Editor | Create and edit content within assigned scope | Unilaterally change publication policy or open storage permissions |
| Approver | Approve content within delegated authority | Bypass technical steps and directly edit the published version |
| Publication service | Deliver the exact approved package to the right channels | Export all source data or change governance permissions |
| Operations unit | Maintain systems and handle incidents per granted permissions | Presume authority to decide publication of all data |

A small organization may allow one person to hold multiple roles if risk permits. The requirement must clearly record that decision and the evidence to retain. For high-impact data, separation of duties or approval by another person may be required. Do not assume all public content requires the same approval workflow.

Write and administrative flows still require proper authentication and authorization even though read flows are open to everyone. The fact that a read API does not require login is no reason to allow update methods to operate anonymously.

## 7. From threat model to security requirements

### 7.1. Characteristic threats

| Threat | Conditions that can lead to an incident | Consequence |
|---|---|---|
| Over-scoped publication | Returning the raw source object or using an export function without field restrictions | Exposure of internal fields, personal data, or technical secrets |
| Premature publication | Hiding only in the UI while the URL, API, or store is already accessible | Exposure of content before release time |
| Unauthorized content modification | Overly broad editing, publishing, or store write permissions | Users trust false content, malicious links, or replaced files |
| Wrong data returned via cache | Public and personalized content sharing cache keys or response sources | One person's private response appears to someone else |
| Serving stale content | Replicas, export files, or indexes not updated alongside the primary copy | Readers receive expired information |
| Disruption or cost amplification | Expensive queries, unbounded file downloads, or shared resources | Service fails to serve readers or impacts source systems |
| False trust / spoofing | Compromising distribution channels, configurations, or domains | Fake content looks like the official version |
| Unintended reuse | Publishing a dataset without evaluating joins or metadata | Inferring sensitive information from seemingly safe content |

Copying the portion of data already approved for publication is not automatically a confidentiality incident. If the primary concern is overload or cost, requirements should address resource quotas and service usage controls. If part of the content is not permitted for everyone to know, classify and control that part before publishing.

### 7.2. Writing requirements with conditions and evidence

A useful requirement must clearly state the subject, mandatory behavior, applicable conditions, boundaries, and acceptance evidence.

For example, "public data must be secure" does not help a developer choose the field set or help a tester decide whether a response is right or wrong. Instead, it can be replaced with: "The public catalog API shall return only fields present in the approved output model and shall source data only from an effective release; drafts and newly added storage-model fields must not automatically appear in responses."

## 8. Illustrative requirement set for a public catalog

The thresholds below belong to a hypothetical project to illustrate measurability. When applying them, owners must choose values based on impact, operational capacity, and usage needs.

| ID | Requirement | Acceptance criteria |
|---|---|---|
| PD-01 | Every public dataset must have an owner, allowed field set, source, publication channels, and approval evidence before initial publication. | Attempt to publish with each mandatory element missing; the release flow is blocked and clearly states the reason. |
| PD-02 | Public APIs and export files shall contain only approved fields; fields added to the storage model must not automatically enter outputs. | Add a test internal field to the source, call all public channels; the field does not appear in output content or metadata. |
| PD-03 | Only approved releases that have reached their effective time may be accessed externally; previews must enforce server-side authorization checks. | Call direct URLs, APIs, attachments, and export endpoints before effective time; unauthorized parties receive no draft content. |
| PD-04 | Anonymous readers must not write, modify, delete, or change release state; all such operations must verify identity and dataset-level permissions. | Attempt update paths using anonymous requests, read-only roles, and out-of-scope editors; data and state remain unchanged. |
| PD-05 | The publication service may write only the exact package with an approved identifier; modifying package content after approval must invalidate the prior approval. | Modify the package or swap references after approval and publish; the operation is rejected and no unapproved public version exists. |
| PD-06 | Personalized responses or responses containing unpublished data must not be placed into a shared cache for public content. | Alternate anonymous, user A, and user B requests through the delivery layer; no private response appears to other users or anonymous requests. |
| PD-07 | Every approval, publication, replacement, or takedown must produce a log recording identity, dataset, release ID, action, result, and timestamp; events must reach the audit store within 5 minutes. | Reconcile test operations against received events, measure latency, and check denied cases as well. |
| PD-08 | When replacing erroneous content, organization-controlled channels and replicas must stop serving the old version within 10 minutes of approving the fix. | Test across managed APIs, pages, CDNs, and export files; after the deadline no checkpoint returns the erroneous version. |
| PD-09 | Public APIs must not allow arbitrary queries against the source; each result page is capped at 100 records and out-of-bounds requests must be handled per the API contract. | Test page limits, unsupported queries, and pagination sequences; never retrieve beyond limits or execute out-of-scope queries. |
| PD-10 | Public releases must have recovery copies linked to approval records; the system must restore an approved release within 30 minutes upon loss of the primary serving store. | Conduct a recovery drill, measure duration, and verify content and release ID against the approved release. |
| PD-11 | In acceptance testing with the specified dataset, configuration, and load of 200 requests/second, at least 95% of valid catalog API requests must complete within 500 milliseconds and server error rate must not exceed 1%. | Load report specifies measurement points, steady-state duration, data, cache state, and results; verify source is not exposed beyond design. |
| PD-12 | Published content and operational events must not contain credentials, technical secrets, or data outside the approved scope. | Use seeded test data with markers, inspect responses, downloadable files, metadata, error paths, logs, and related export channels. |

PD-08 commits only to channels and replicas controlled by the organization. The specification must list them and the measurement locations. For copies cached by third parties, search engine results, or already-downloaded content, notification or takedown request procedures may be needed, but absolute technical recall should not be promised.

PD-09 is a per-request limit and is not sufficient by itself to prevent overload. If many concurrent requests can still exhaust resources, additional requirements are needed for query budgets, concurrency limits, client-tier quotas, or load shedding. Do not simply write "has pagination" and treat availability risk as resolved.

PD-11 is an acceptance criterion under defined test conditions, not a continuous real-world availability SLA. Operational service targets must additionally specify measurement intervals, success definitions, observation points, and downtime calculation rules.

## 9. One way to express a publication gate

The pseudocode below illustrates the checks that need to happen on the server side. The functions express concepts only, not a complete library or implementation pattern:

```text
publish(actor, releaseId, currentTime):
    require authenticated(actor)
    release = loadRelease(releaseId)
    require authorized(actor, "publish", release.datasetId)
    require release.classification == "public"
    require release.state == "approved"
    require currentTime >= release.effectiveFrom
    require approvalMatchesExactContent(release)
    require outputMatchesApprovedSchema(release)
    require requiredContentChecksPassed(release)

    publicationId = activateApprovedRelease(release)
    recordPublicationEvent(actor, releaseId, publicationId)
    return publicationId
```

The `approved` state is trustworthy only when state creation and transitions are also protected. An unauthorized person must not be able to edit a record directly to `approved` and pass through the publication gate. Likewise, reviewing one version and publishing another creates a gap between check and use. Approval must be bound to the exact immutable content or version being released.

The public read path should fetch data from the published source rather than reading all records and relying on the UI to hide drafts:

```text
getPublicProduct(productId):
    release = loadActivePublicRelease()
    require release.isEffective
    product = release.findPublishedProduct(productId)
    if product does not exist:
        return notFound
    return mapToApprovedPublicFields(product, release.id)
```

This model still needs to handle concurrency, caching, logging failures, and release replacement according to the actual design. If activation succeeds but the system loses publication evidence, there must be a reliable event storage or reconciliation mechanism so no audit gap is created. A pseudocode snippet does not by itself prove those properties are satisfied.

## 10. Lifecycle management after publication

### 10.1. Creation, approval, and publication

During creation, content that is unlabeled or lacks a publication decision must be handled according to the organization's safe default rule. Do not default to public merely because a label is missing.

Before approval, inspect the exact output version: data fields, hidden content, attachments, metadata, links, and source information. When publishing a derived dataset, retain evidence of the transformation rules and an appropriate risk assessment.

Upon release, record the relationship between approver, approved version, effective time, and target channels. This supports both change traceability and remediation of an erroneous publication.

### 10.2. Updates and replacement

New content must be re-evaluated when scope or publication meaning changes. A "description" field that previously held only product details might start being used to record contact names; the old public label does not automatically cover the new purpose.

Update requirements must specify:

- Does an update replace the old version or create a new version so users can select versions?
- How do readers identify the version and effective time?
- Which replicas must be updated synchronously or within an allowed lag?
- When an update partially fails, which version does the system continue serving and who is alerted?
- When rolling back to a prior version, is that version still approved and compliant with current publication conditions?

Rolling back to an older version is not always a safe recovery. The older version might contain retracted information or an untrusted link. Recovery procedures must check validity conditions rather than simply picking the most recent stored file.

### 10.3. Takedown and reclassification

When content is discovered that should not be public, the serving source can be blocked, the published release disabled, and deletion requested for controlled copies. At the same time, preserve evidence and assess the scope of access that occurred.

Removing from the main page does not prove the data has disappeared from exports, direct URLs, caches, search engines, or downloaded copies. Therefore, initial publication decisions must account for the likelihood that content can be copied and is hard to recall completely.

Content may be reclassified to a restricted level for future serving, but that decision does not reverse the fact that others already know the content. Records should distinguish **current access state** from **publication history** to avoid false conclusions about confidentiality.

## 11. Risk-proportional logging and recovery

### 11.1. Recording the right events for investigation

For public data, valuable events typically include permission changes, source configuration edits, approvals, publications, replacements, takedowns, and detected discrepancies across channels. Traffic and error metrics may be needed to recognize overload or anomalous activity.

Every reader's network address or identifier does not necessarily need to be retained forever just because the page is public. Logging requirements must state purpose, data fields, access permissions, and retention period. Access logs may contain data requiring protection even when the read content is public.

Example publication event:

```json
{
  "event_type": "public_release_activated",
  "dataset_id": "PUBLIC-PRODUCT-CATALOG",
  "release_id": "catalog-2026-11-r3",
  "actor_id": "catalog-publisher-service",
  "approval_ref": "approval-example-024",
  "timestamp": "2026-11-20T00:00:01Z",
  "result": "success",
  "correlation_id": "publication-example-089"
}
```

Do not log the entire source data in events for debugging convenience. Doing so can create an unintended disclosure path to monitoring tools or operators who lack permission to read the source.

### 11.2. Recovering both content and trust in the source

Recovery copies must include content, version, linkage to approval, and configurations required to serve the correct version. Restoring files alone without verifying they belong to a valid release can re-expose erroneous content to the public.

Drills should verify that content is loadable, write permissions are properly restricted, URLs and caches point to the intended version, and version indicators allow users to distinguish releases. If a publication channel was compromised, content recovery must be accompanied by remediation of altered administrative permissions and configurations.

For content requiring verification when distributed through third-party channels, appropriate signatures or integrity checksums may be designed. However, a hash placed beside a file in the same compromised location does not protect against an attacker who alters both. Requirements must specify a trusted verification source for recipients. Integrity checks also do not prove that approved content is business-accurate.

## 12. Full traceability example of a publication risk

Suppose the sales team creates a draft catalog for next month. The storage object contains name, description, public price, cost price, and negotiation notes. A new API accidentally returns this object directly to everyone.

| Link in chain | Specific content |
|---|---|
| Asset and scope | Approved catalog release is public output; cost price, notes, and drafts are outside that scope |
| Security objective | The public reads the exact effective release without receiving internal data |
| Threat | Calling the API or export file directly to retrieve fields hidden by the UI |
| Risk | Exposure of negotiation details and premature disclosure of unapproved prices |
| Requirements | PD-02 for field set, PD-03 for state and timing, PD-12 for output paths |
| Architectural decisions | Dedicated output model, approved release source, server-side publication gate |
| Positive tests | Able to read effective release with exact field set and release ID |
| Negative tests | Unable to read drafts via direct URL, API query, export file, or older UI version |
| Change tests | Adding a new internal field to the source does not alter the public field set |
| Evidence | Approval records, output contract test results, publication logs, and distribution channel checks |

Testing only by looking at the UI is insufficient because browsers can receive data fields without displaying them. Testing only one endpoint can miss CSV downloads, attachments, or legacy APIs. The list of publication channels in the asset record serves as the basis for scoping verification.

After a change is released, evidence must show that the running production version matches the approved release. Having a passing test on a developer's machine does not prove that storage or CDN configurations in the serving environment are correct.

## 13. Common mistakes

| Mistake | Consequence | How to specify more clearly |
|---|---|---|
| "If it's readable online, it's public" | Legitimizes an unintended disclosure incident | Base on publication authority and authorized classification decisions |
| "Public needs no security" | Overlooks unauthorized modification, source spoofing, and outages | Independently evaluate confidentiality, integrity, availability, and timeliness |
| "The whole table is public because some fields are displayed" | Exposes internal data on export or when new fields are added | Define classification unit and an allowlisted output model |
| "Hiding buttons or paths is enough to protect drafts" | Direct access still retrieves content | Enforce authorization and state checks on servers, storage, and all export paths |
| "Removing names makes it safe to publish" | Identity can be inferred via attributes or other datasets | Evaluate output, granularity, and linkability |
| "Everyone can read, so anyone can edit" | Loss of official source integrity | Separate public read access from editing and publishing permissions |
| "Deleting the main page means it is recalled" | Old copies continue appearing in other channels | Inventory channels, control replicas, and state recall limits |
| "The file has a hash so it cannot be forged" | Attackers can replace both file and hash if they control the same source | Specify a trusted verification source and threat model |

## 14. Required deliverables when specifying public data

Security requirements authors must produce deliverables that can be handed over to architecture, development, QA, and operations teams:

1. **Classification decision:** what data, which version, at what time, and by whom is authorized for publication.
2. **Output boundary:** field sets, records, hidden content, and transformations permitted to reach the public.
3. **Permission model:** who reads, who edits, who approves, who publishes, and who modifies configurations.
4. **Protection requirements:** controls against out-of-scope publication, unauthorized modification, stale content, disruption, and resource abuse.
5. **Lifecycle plan:** updates, corrections, takedowns, recovery, and management of distributed copies.
6. **Verification evidence:** positive tests, negative tests, field-addition tests, publication channel checks, and recovery drills.

A clear public classification decision allows the system to open the exact data that should be open while maintaining control over sources, changes, and operations. When that decision is linked to risks, architecture, and test criteria, the classification label becomes an actionable basis for enforcing security requirements throughout the development lifecycle.
