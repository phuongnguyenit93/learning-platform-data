# Public — public data classification level

**Public** is the classification level for information that the organization **is permitted and has decided to release broadly** to the public, or has a policy allowing public sharing for a defined scope and purpose. In an internal data classification model, Public is typically the level with the **fewest requirements to keep information confidential from readers**, but it does not mean the content may be modified arbitrarily, distributed unconditionally, or carries no risk.

This lesson belongs to the **Classification Levels** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. Here, labeling data as Public connects directly to **data inventory**, **sensitivity classification**, **purpose definition**, **minimization of published fields**, **masking**, **sharing restrictions**, **retention**, **data deletion/removal**, and controlling copies across **logs, backups, CDNs, and test environments**.

> **Convention:** Public is an **illustrative label in an organization's classification policy**, not a universal legal status. Level names, criteria, and approval authorities must follow organizational policy. Information visible publicly on the Internet does not automatically grant the organization the right to collect, reuse, or republish it.

## 1. What does Public mean in a classification model?

Data classification is usually based on the consequences if information is disclosed, altered, or unavailable. With Public, the organization accepts that **unauthenticated individuals may read the approved published version of the information**.

Examples of assets that may be classified as Public **after approval**:

- Released product overview pages, publicly listed prices, and public purchase terms.
- Published public API documentation, user guides, or reviewed technical articles.
- Issued press releases and public contact information authorized by the organization for publication.
- Aggregated statistical datasets evaluated to avoid disclosing personal data, trade secrets, or overly small groups.
- Privacy policies, terms of service, public maintenance schedules, and officially published software release notes.

**Information cannot be labeled Public merely because it looks "harmless."** Unpublished press release drafts, price tables taking effect next week, customer lists, procurement costs, infrastructure configurations, API keys, and user logs all require separate assessment.

### Public still has three protection attributes

| Security attribute | Need for Public content | Example impact when controls are missing |
| --- | --- | --- |
| **Confidentiality** | Usually no need to block authorized readers from receiving the published version. | Content published prematurely or accompanied by unapproved fields can cause a leak even if the page is labeled Public. |
| **Integrity** | **Critical:** only authorized parties may edit, publish, replace, or withdraw content. | Attackers alter prices, download URLs, installation instructions, or contact details on the website. |
| **Availability** | Depends on the criticality of the publication channel and service commitments. | Incident troubleshooting pages or public APIs go down when users need them. |

Therefore, "Public" primarily refers to the **right to read the published version**. It is not a "no security needed" label, nor does it allow every employee to publish content.

## 2. Distinguishing Public from other classification levels

Classification level names and counts may vary by organization. The following table uses an **illustrative** model consisting of Public, Internal, Confidential, and Restricted.

| Illustrative level | Authorized audience | Common examples | Sharing conditions |
| --- | --- | --- | --- |
| **Public** | General public, within the approved publication scope. | Product pages, issued press releases. | Correct version, purpose, timing, and permitted publication channel. |
| **Internal** | Personnel or systems within the organization with a business need. | Internal processing procedures, unpublished on-call schedules. | Restricted internally; expansion must be assessed. |
| **Confidential** | Groups authorized by task/assignment. | Unpublished contracts, partner quotes, customer records. | Clear access control, sharing controls, protection at rest and in transit. |
| **Restricted** | Very narrow group per policy. | Secret keys, sensitive data with high impact, specially protected information. | Strict controls, least-privilege access, and appropriate monitoring. |

**Do not infer levels from table names or storage locations.** A product database may contain **Public product descriptions**, **Confidential supplier costs**, **internal identifiers**, and **unpublished draft prices**. Assessment must examine **fields, records, release status, and usage flows**, rather than applying a single label to the entire object by default.

A document can also change status over time: a press release **before release time** is not yet Public; **after approval and publication**, the published version may be Public. Revision records, internal comments, and source substantiation documents may still retain different levels.

## 3. Criteria for labeling a dataset as Public

Choosing Public must answer the following questions:

1. **Right to publish:** Does the organization have the right to publish or share this information? Are there copyright, contractual, trade secret, or legal constraints?
2. **Decision authority:** Has the data owner or an authorized party approved the exact dataset and version?
3. **Clear purpose:** What does the public reader need to know? Are any fields strictly for internal operations?
4. **No exposure of restricted data:** Do the content, metadata, images, attachments, revision history, or hidden properties contain personal data, secrets, or unpublished information?
5. **Combination risk:** When combined with other public sources, could the content infer identities, sensitive locations, unpublished revenue, or protected data?
6. **Accuracy and context:** Is the content the right version, currently effective, and non-misleading when taken out of context?
7. **Distribution scope:** Which websites, APIs, downloadable documents, CDNs, or public repositories are permitted to hold this version?
8. **Post-publication management:** Who updates, corrects, replaces, or removes the content if conditions change?

If evidence is missing for any criterion, **do not rush to label as Public**. Keep current controls in place and route to the data owner for assessment instead of using Public as the default label for unknown data.

### Do not confuse similar-looking concepts

| Concept | Automatically equivalent to Public? | Reason |
| --- | --- | --- |
| Data appearing on a website | **No** | It may have been uploaded by mistake, leaked, unauthorized, or intended only for logged-in users. |
| Data without personal names | **No** | IDs, locations, attribute combinations, and small groups can still identify individuals. |
| Encrypted data | **No** | Encryption is a protective measure, not proof of permission to publish. |
| Masked data | **No** | Remaining fields, metadata, or masked values may still be sensitive. |
| Document with an "unlisted" link | **No** | Hard-to-guess URLs or exclusion from search engines is not an access control mechanism. |
| Licensed open data | **Possibly** | Must check license terms, reuse limits, accuracy, and personal data requirements. |
| Content approved for public release | **Usually yes** | The label applies strictly to the approved scope/version; it does not extend to drafts and related source data. |

## 4. How Public relates to data minimization

Once the **publication** purpose is defined, continue by asking: "**Which fields does the public need to receive to achieve that purpose?**" For Public data, minimization is the decision made right before the publication boundary.

A product page may need **name, description, image, selling price, and public stock status**. It may not need **supplier cost, specific warehouse, supplier email, internal price change history, or IDs of purchasing customers**.

| Source data | Needed on the public product interface? | Example decision |
| --- | --- | --- |
| Published `product_code` | Yes, to reference the product. | Allow. |
| Reviewed `display_name`, `description` | Yes, for customers to understand the product. | Allow. |
| Effective `public_price`, `currency` | Yes, to display price. | Allow based on effective schedule. |
| `stock_available` as yes/no | Possibly, if serving purchase decisions. | Prefer a flag over exact count if sufficient. |
| `supplier_cost` | No. | Exclude from Public response. |
| `supplier_contact_private` | No. | Exclude from public payload and docs. |
| `draft_next_price` | No before release time. | Keep in internal system until approved for publication. |
| `last_customer_id`, `last_request_ip` | No. | Do not output to Public API/docs. |
| `internal_moderation_notes` | No. | Store only in appropriate internal locations. |

**Enforcement principle:** strip data at the **server/API/artifact generation step**; do not send the full record and merely hide fields using CSS or the UI. Data sent to the browser can be inspected in responses, caches, network logs, and other tools.

### "Public" does not exempt personal data protection requirements

Personal information already made public in one place **does not automatically allow** an organization to scrape, copy, or republish it for every purpose. When content intended for publication contains personal data, verify the legal/processing basis, purpose, notice, individual rights, necessity, and applicable regulations. Exercise particular caution with minors, health information, precise locations, and data linkable to an individual.

Aggregated data must also be evaluated for **re-identification risk**. For example, reporting the number of deliveries in a very small area on a single day could reveal a specific household's behavior, even without names or phone numbers.

## 5. Lifecycle from draft to Public information

**Do not label a document or record as Public immediately upon creation.** In many workflows, content goes through stages:

```mermaid
flowchart TD
    A["Draft / source data"] --> B["Define publication purpose and audience"]
    B --> C["Classify fields and assess publication rights"]
    C --> D["Filter data, metadata, and attachments"]
    D --> E{"Eligible and approved?"}
    E -- "Not yet" --> F["Keep in restricted scope; revise or add evidence"]
    F --> C
    E -- "Yes" --> G["Finalize Public version and distribution channel"]
    G --> H["Controlled publication"]
    H --> I["Monitor drift, update, and unpublish when needed"]
```

Decisions to record at key milestones:

| Stage | Checks | Output |
| --- | --- | --- |
| **Draft** | Who created it; source data and unpublished components? | Document with owner and provisional classification level. |
| **Review** | Purpose, publication rights, classification and minimization, accuracy. | List of retained fields/content and content to remove. |
| **Approval** | Who holds approval authority, scope, timing, version. | Traceable publication decision. |
| **Publish** | Exact approved content; configuration, write permissions, and cache. | Public artifact/endpoint with version ID. |
| **Maintain** | Detecting outdated content, legal/business changes. | Updated version or alert requiring review. |
| **Retire / Unpublish** | Need to remove, archive history, handle cache and partners? | Record of version closure and revocation limitations. |

Classification rules must clarify: **"The approved published release carries the Public label"**, while drafts, internal discussion history, or source data may retain different labels. A publication decision does not automatically relabel the entire underlying database.

## 6. Technical example: Public Product API

Suppose the product service has an internal object:

```json
{
  "id": "p-1002",
  "display_name": "Bình giữ nhiệt",
  "description": "Dung tích 500 ml",
  "public_price": 199000,
  "currency": "VND",
  "stock_units": 18,
  "warehouse_zone": "WH-04",
  "supplier_cost": 117000,
  "supplier_email": "private-supplier@example.org",
  "draft_next_price": 179000,
  "internal_review_note": "Chờ phê duyệt chương trình tháng tới"
}
```

For displaying a storefront page, the Public API only needs an approved **response contract**:

```http
GET /api/public/products/p-1002
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "product_code": "p-1002",
  "display_name": "Bình giữ nhiệt",
  "description": "Dung tích 500 ml",
  "price": 199000,
  "currency": "VND",
  "availability": "IN_STOCK"
}
```

The `availability` value is derived from stock quantity rather than exposing exact inventory counts, **if the purpose only requires knowing whether the item is in stock**. If the business needs to publish exact stock counts, publication rights and risks must be reviewed separately.

### Explicit mapping with a DTO

In a Java/Spring Boot application, a fixed response DTO created specifically for the public boundary can be used:

```java
public record PublicProductDto(
    String productCode,
    String displayName,
    String description,
    long price,
    String currency,
    String availability
) {
    public static PublicProductDto fromApproved(Product product) {
        return new PublicProductDto(
            product.getPublicCode(),
            product.getDisplayName(),
            product.getApprovedDescription(),
            product.getEffectivePublicPrice(),
            product.getCurrency(),
            product.getAvailableUnits() > 0 ? "IN_STOCK" : "OUT_OF_STOCK"
        );
    }
}
```

This snippet only illustrates mapping; a real implementation must also check **published state, release authorization, price effective dates, currency formatting, query authorization, and error handling**. The mapping function does not by itself guarantee every `Product` record is allowed to be displayed: the controller/service must enforce the publication policy before invoking the DTO.

**Avoid this anti-pattern:** returning a raw JPA entity or `Map<String, Object>` containing all fields and expecting the frontend to hide sensitive ones. Whenever a new field is added to the entity, the public response can inadvertently expand.

### Contract testing and non-leakage verification

Example assertions on the public response:

```text
GET /api/public/products/{id}
- Contains only product_code, display_name, description, price, currency, availability.
- Does not contain supplier_cost, supplier_email, stock_units, warehouse_zone.
- Does not contain draft_next_price or internal_review_note.
- Does not expose products that are not approved/published.
- No sensitive information found in error responses or debug payloads.
```

Test conditions must assert against the **approved schema**, not merely a static blocklist of sensitive field names. When the API changes, tests should fail if an unreviewed property appears.

## 7. Protection controls for Public information

Making **read** access public does not mean making **write, replacement, or configuration** access public.

| Control group | Why it is needed | Illustrative measures |
| --- | --- | --- |
| **Edit and release permissions** | Prevent unintended changes to prices, docs, or download URLs. | Separate author, reviewer, and publisher roles; task-based permissions. |
| **Content integrity** | Prevent page tampering, accidental artifact release, or malicious injection. | Reviews, CI/CD, artifact checks, signatures/hashes where appropriate. |
| **Transport security** | Prevent spoofing or tampering with content in transit. | HTTPS/TLS, appropriate CDN and certificate configuration. |
| **Availability** | Public content may face heavy load or attacks. | Caching, appropriate rate limits, monitoring, content recovery. |
| **Source system protection** | Public read endpoints are still an attack surface. | Input validation, DB privilege separation, injection prevention, error controls. |
| **Monitoring and logging** | Detect anomalous changes and release errors. | Audit publishers and version changes; minimal access logging. |
| **Accompanying data management** | Metadata or logs may remain private even if content is Public. | Strip unnecessary EXIF/metadata; do not log tokens or sensitive bodies. |
| **Withdrawal/update** | Content errors or leaks discovered post-publication. | Page takedown process, cache purge, recipient notification where feasible. |

Practical measures depend on content criticality. A product description page requires price integrity and publication state controls; a public software distribution may require stricter artifact signature/integrity verification.

### Minimal threat model

An attacker **does not need to steal** Public data to cause harm: they can alter installation instructions into malicious commands, replace payment account numbers, insert phishing links, or delete documentation. Therefore, Public cannot be used as an excuse to skip authentication on content management APIs, bypass change checks, or grant write permissions to all users.

## 8. Public does not mean unlimited right to use data

Three aspects must be distinguished:

- **Readable:** who has permission to view the release?
- **Reusable:** do copyright, licenses, data terms, or legal restrictions permit copying, modifying, distributing, or commercializing it?
- **Personal data processing:** if the data concerns individuals, does the new processing activity have a valid basis and meet applicable conditions?

A government agency dataset posted publicly may carry a specific license or terms of use. A photo on a public page does not prove the organization can use it in advertisements. An email address displayed on a website is not permission to send arbitrary marketing messages.

**Internal classification** addresses information protection requirements inside the organization; **licenses and applicable law** address usage/reuse rights. Both must be recorded and reviewed separately.

## 9. Labeling Public in data inventory and data map

An inventory record labeled Public should contain enough information to prove **which exact asset is permitted for publication**:

| Metadata field | Example value | Meaning |
| --- | --- | --- |
| `asset_id` | `public_product_catalog_v1` | Asset/version with a stable ID. |
| `classification` | `PUBLIC` | Label per approved policy. |
| `publication_scope` | `website_and_public_api` | Permitted distribution channels. |
| `purpose` | `show_product_information` | Publication purpose. |
| `approved_fields` | `product_code, display_name, price` | Permitted output fields. |
| `source_asset` | `product_catalog_internal` | Origin; may carry a higher label. |
| `data_owner` | `catalog_product_owner` | Decision-maker and approver. |
| `approval_ref` | `PUB-2026-001` | Reference to release decision. |
| `effective_from` | Valid release timestamp | Distinguishes draft from published release. |
| `review_trigger` | `price_change_or_new_field` | Events requiring re-evaluation. |
| `retirement_rule` | Per content policy | Expiration, version replacement, or removal. |

Sample YAML metadata description:

```yaml
asset_id: public_product_catalog_v1
classification: PUBLIC
purpose: "Display released products"
source_asset: product_catalog_internal
publication_scope:
  - official_website
  - public_product_api
approved_fields:
  - product_code
  - display_name
  - approved_description
  - effective_public_price
  - currency
  - availability
excluded_fields:
  - supplier_cost
  - supplier_email
  - warehouse_zone
  - draft_next_price
data_owner: catalog_product_owner
approval_ref: PUB-2026-001
publication_state: published
review_trigger:
  - new_public_field
  - pricing_rule_changed
  - personal_data_detected
retirement_rule: "Per content update and takedown policy"
```

This is an educational template, not a mandatory schema for every organization. The `excluded_fields` field helps reviewers understand boundaries; it is not necessary to store a list of all internal fields inside an actual Public artifact.

### Publication flow diagram

```mermaid
flowchart LR
    I[("Internal catalog\nmultiple classification levels")] --> R["Review purpose, fields, and publication rights"]
    R --> P["Projection: approved fields only"]
    P --> A["Approve version"]
    A --> C[("Public Catalog")]
    C --> W["Website / Public API"]
    W --> N["Browser / CDN cache"]
    I --> L[("Internal logs and backups\nwith separate policies")]
```

**Remember:** labeling a **published derived version** as Public does not make the source system, logs, backups, or accompanying user records Public. Even access logs of a public page may contain IPs and identifiers, requiring separate classification and retention.

## 10. Lifecycle of Public information, retention, and data removal

Because Public content can be copied freely, **removing it from a website does not guarantee deletion of every copy outside the organization**. Lifecycle design must clarify what is actually within control.

| Scenario | Action | Limitations to understand |
| --- | --- | --- |
| Price or description update | Publish exact version; update API/CDN/cache as designed. | Clients may still use stale versions during cache TTL. |
| Content expired | Remove from active channels; retain internal record if basis remains. | Historical archives / public archives may follow separate policies. |
| Accidental publication of sensitive data | Stop serving, revoke public access, purge caches, and trigger incident response. | Copies saved by users/crawlers may exist; complete recall is not guaranteed. |
| User request regarding personal data | Verify rights and scope, assess obligations, act at source and controlled recipients. | Legal/technical limits apply to external copies and immutable backups. |
| License or publication rights change | Identify affected versions, notify, and update distribution. | Rights over already distributed copies may depend on applicable terms. |
| Backups containing old publications | Enforce retention and restore procedures. | After restore, ensure current publication state is re-applied. |

**Retention of Public content does not default to "keep forever."** Some content requires historical archiving for reference; other content must be replaced or removed. Purpose, policy, owner, and specific duration must be defined for each category.

**Public does not mean unlimited deletion power:** once a release has been downloaded by third parties, deleting it on the server cannot recall every copy; therefore preventing improper publication **before release** is more important than relying solely on post-release takedown.

## 11. Another example: publishing aggregated reports

An application wants to publish "completed deliveries per day by region" so customers can track performance.

The source may contain `order_id`, `customer_id`, `delivery_address`, `completed_at`, `delivery_region`, and `courier_id`. Public data **does not need** names, IDs, addresses, or individual orders.

Example of a derived table:

```sql
SELECT
    CAST(completed_at AS DATE) AS completed_date,
    delivery_region,
    COUNT(*) AS delivered_count
FROM orders
WHERE order_status = 'COMPLETED'
GROUP BY CAST(completed_at AS DATE), delivery_region;
```

This query **only produces aggregated output** and is not sufficient to prove the dataset is safe to publish. Evaluate:

1. Does any region/date have too few orders, allowing an individual or household to be inferred?
2. Can daily tables be combined with other reports to infer an individual's delivery history?
3. Should regions be merged, time windows widened, minimum publication thresholds set, or other protection techniques applied as required?
4. Has accuracy been verified and has the owner approved the output?
5. Are there limits on license, usage purpose, or publication duration?

**This is an illustrative example**, not guaranteed anonymization. Aggregated SQL does not automatically turn derived data into Public. Only when evaluated publication conditions are met is the version labeled Public.

## 12. Common mistakes when operating Public content

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| Labeling all system-generated content Public by default. | May expose drafts, personal info, and configs. | Review and approval workflow based on source/purpose. |
| Using CSS to hide internal fields from the frontend. | Data remains in API responses and network tools. | Use response DTOs and server-side projection. |
| Labeling a database Public because a few fields are published. | Other fields may be sensitive. | Label at asset/field/version granularity; separate derived outputs. |
| Treating "unindexed" files as private. | Anyone with the link can still read, cache, or share them. | Use authentication/authorization if not public. |
| Skipping write controls because data is readable by everyone. | Easy tampering with content, download links, and prices. | Restrict publish permissions, audit, and enforce integrity controls. |
| Publishing aggregated data without checking small groups. | Risks re-identification or inferring underlying records. | Assess linkage risk, group counts, and approve output scope. |
| Removing a page without handling managed CDNs/caches/archives. | Old content continues to be served. | Unpublish/purge workflow, verify outcome, and document limits. |
| Treating images and metadata as identical to approved content. | EXIF, GPS, author, notes, or hidden comments may leak. | Inspect attachments, hidden attributes, and metadata before release. |
| Logging request bodies or tokens on public endpoints. | Logs become assets holding sensitive data. | Redact, use structured logging, and enforce separate retention. |

## 13. Pre-labeling review workflow for Public

The following short sequence can be used during a product review:

1. **Scope the asset:** which exact records, files, fields, endpoints, or release will be published?
2. **Describe the purpose:** what information does the public reader need to achieve that purpose?
3. **Analyze source and rights:** does the owner have publication rights; are there contractual, legal, license, or personal data constraints?
4. **Minimize:** remove redundant fields, drafts, hidden metadata, sensitive identifiers/attributes; limit granularity and release timing.
5. **Assess combination/re-identification:** could the Public asset reveal protected info when joined with other data?
6. **Traceable approval:** confirm exact content, version, channel, approver, and effective period.
7. **Publication controls:** write permissions, TLS, integrity, caching, data flow diagram, and takedown mechanism.
8. **Post-release verification:** verify live responses/files contain only approved content; logs, backups, and drafts keep separate classifications.
9. **Define re-review triggers:** changes to fields, pricing, docs, laws, suppliers, publication errors, or expiration.

A review decision should answer: **"Who approved which version to be published on which channel, on what basis, and what data was excluded?"**

## 14. Acceptance checklist

- [ ] Purpose and permitted Public audience are clearly defined.
- [ ] Public release is separated from drafts and source assets.
- [ ] Publication rights, copyright, terms, and legal conditions have been checked.
- [ ] No unassessed personal/secret data is present, including metadata and attachments.
- [ ] Public field set is minimal; full internal objects are never returned.
- [ ] Sensitive fields in APIs, error responses, logs, and traces are properly filtered.
- [ ] Aggregated data has been checked for small-group/linkage re-identification.
- [ ] Owner, approver, version ID, and publication channel scope are recorded.
- [ ] Edit and publish permissions are restricted; integrity controls are in place.
- [ ] Plans exist for cache/CDN, availability, updates, rollback, and unpublishing.
- [ ] Data inventory and data map reflect Public copies and differently labeled internal flows.
- [ ] Retention and handling upon expiration or error are defined per data type.
- [ ] Live responses/files are checked after publication and upon schema changes.

## 15. Hands-on exercise: classifying data for a product page

**Context:** An e-commerce platform wants to expose its catalog on its website and Public API. The source table contains:

```text
product_id
name
description
current_public_price
next_month_price_draft
supplier_cost
warehouse_address
available_units
product_image
image_exif_location
internal_quality_review
customer_review_public_text
customer_email
```

The product team argues "this is the product table, so label the entire table Public" and plans to return the raw JSON entity to the browser.

**Tasks:** (a) Identify fields eligible for the public release and their conditions; (b) fields to exclude or transform; (c) describe a minimal API response; (d) specify who approves and at which step; (e) list post-publication controls.

**Suggested solution:**

- `product_id` (if the code is permitted for release), `name`, `description`, `current_public_price`, and reviewed images are Public candidates.
- `available_units` can be converted to an `IN_STOCK` flag if customers only need availability status.
- `next_month_price_draft`, `supplier_cost`, `warehouse_address`, and `internal_quality_review` do not need publication and must remain in a protected scope.
- Strip or sanitize `image_exif_location`. `customer_review_public_text` may only be released after appropriate rights/purpose verification and review for personal data in the text; **do not output `customer_email`** as it does not serve the product page.
- Create a public DTO matching approved fields, with owner/approval and contract tests. Check logs, CDN, and attachments. When updating prices, publish versions at the right time with a rollback path.

**Advanced question:** If the same product image is used in a test environment but its metadata contains the warehouse GPS location where it was shot, should the released image and the source file carry the same label? Explain why **each version/derivative** should be assessed individually.

Public is a classification level that supports **intentional, controlled information sharing**. Sound decisions start with publication rights, purpose, and minimal data, then protect integrity, availability, and release lifecycle. The Public classification applies only to the **approved content scope**, and does not spread to all related copies, logs, drafts, or source data.
