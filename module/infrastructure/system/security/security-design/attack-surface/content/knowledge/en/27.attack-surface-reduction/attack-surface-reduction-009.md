# Minimize data collection

## Learning objectives

After this lesson, you will be able to:

- Explain data minimization and the relationship between collected data volume and the attack surface.
- Distinguish data necessary for a business purpose from optional data and redundant collection.
- Identify collection sources across web, mobile, APIs, cloud, identity, logs, telemetry, queues, and third-party integrations.
- Build an inventory covering data elements, purpose, owner, recipients, locations, retention, and controls.
- Translate purpose into field allowlists and minimal schemas.
- Reduce data at collection, transmission, processing, storage, observability, and sharing points.
- Design appropriate masking, tokenization, aggregation, and pseudonymization without confusing them with anonymization.
- Eliminate unnecessary data from logs, traces, metrics, caches, exports, test fixtures, and redundant copies.
- Assess risk when data is repurposed or transferred to another processor.
- Establish retention, deletion, access reviews, and data lineage to prevent uncontrolled data persistence.
- Measure data reduction effectiveness and test using synthetic/canary data within approved scope.

## 1. What is data minimization?

**Data minimization** is the principle of collecting, using, transmitting, and storing only the data necessary for a defined purpose, within an appropriate scope and duration.

Systems often collect more data than necessary because:
- Teams want to retain it "just in case" for the future.
- Forms or APIs share a single common schema across multiple use cases.
- Telemetry logs full request/response bodies for debugging convenience.
- Analytics ingests raw events instead of aggregated fields.
- Data is copied across environments and tools without an owner.
- Fields are added to schemas without clear consumers or purposes.
- Legacy data persists in caches, exports, backups, or logs after the use case ends.

Data minimization requires answering: what data is truly needed, needed by whom, for what purpose, stored where, kept for how long, and who is accountable.

### 1.1. Data minimization is more than deleting data

Data can be reduced at multiple points:
- Do not request unneeded fields during collection.
- Do not accept unsupported fields in APIs.
- Do not forward entire records to downstream services.
- Do not store values when only outcomes or statuses are needed.
- Do not include payloads in logs/traces/metrics.
- Do not create unnecessary copies or exports.
- Limit storage duration and delete once purpose expires.
- Use aggregated or synthetic data instead of raw data.

### 1.2. Distinguishing from data retention

- **Data minimization:** reducing the volume and types of data collected/processed.
- **Retention limitation:** limiting how long data is stored.
- **Purpose limitation:** limiting the purposes for which data is used.
- **Access control:** limiting who can access data.

These principles complement one another. Promptly deleting unneeded data is helpful, yet not collecting it in the first place is better.

## 2. Why does data minimization reduce the attack surface?

Every piece of collected data introduces assets, fields, endpoints, access rights, transmission flows, copies, logs, and protection obligations.

Collecting less can:
- Reduce the number of sensitive fields the application must protect.
- Reduce the number of services and operators needing read access.
- Reduce database columns, indexes, cache keys, and event fields.
- Reduce the volume of data exposed if credentials or services are compromised.
- Reduce data appearing in logs, traces, backups, and support bundles.
- Reduce recipients, processors, and cross-region transfers.
- Shrink handling scope during incidents or deletion requests.
- Lower storage, bandwidth, analysis, and control costs.

### 2.1. Attack surface by data

A new field can entail:
1. Collection at a form or API.
2. Validation and transformation.
3. Database columns and indexes.
4. Authorization and roles.
5. API responses or events.
6. Caches, logs, and telemetry.
7. Backups and replicas.
8. Analytics and third-party sharing.
9. Retention, deletion, and access reviews.

If a field is unnecessary, eliminating it early avoids building and maintaining every dependent control.

### 2.2. Reducing blast radius

If a service stores only a customer reference instead of a full copy of the customer profile, compromising that service may yield smaller impact. This reduces potential consequences rather than guaranteeing the service cannot be exploited.

### 2.3. Does not replace other controls

Data minimization does not replace authentication, authorization, encryption, secure coding, monitoring, or backups. Remaining data still requires protection commensurate with its classification and threat model.

## 3. Defining purpose before selecting fields

You cannot decide which fields are minimal without first knowing the purpose of collection.

For each use case, record:
- Specific business purpose and function.
- Actors or user groups.
- Relevant data subjects or resources.
- Decisions or processing to be performed.
- Input fields that genuinely affect the outcome.
- Recipients and downstream consumers.
- When the data is needed.
- How long it must be retained.
- Accountable owner.
- Applicable basis/policy or approval.

### 3.1. Purpose must be specific

"Analytics," "improving the service," or "just in case" are overly broad without explicit goals, consumers, and limits.

Example:
- Specific purpose: sending electronic invoices to customers.
- Required data: billing email and transaction ID.
- Potentially unnecessary data: date of birth, home address if the invoice does not require it.
- Consumers: billing service and approved email provider.
- Retention: per invoicing policy and applicable obligations.

### 3.2. One purpose can span multiple workflows

Do not use a "one size fits all" form or schema if workflows need different data. Split fields by use case and require them only when the corresponding function genuinely needs them.

### 3.3. Purpose change

When collected data is used for a new purpose, re-evaluate necessity, compatibility, authorization, classification, retention, and recipients. Existing possession of data does not automatically permit reuse.

## 4. Classifying data elements and necessity

Evaluate each field independently rather than classifying only the whole record.

| Field group | Meaning | Action |
|---|---|---|
| Required | Needed to fulfill the purpose | Collect and protect per classification |
| Conditional | Needed only in specific cases | Request only when the condition arises |
| Optional | Secondary feature, does not affect core purpose | Do not collect by default |
| Derived | Computed from other data | Determine if result can replace raw input |
| Redundant | Duplicate or inferable from another field | Remove or consolidate |
| Unjustified | Lacks clear purpose/owner | Do not collect; review existing data |
| Security-required | Needed for protection, audit, or detection | Scope content and retention to risk |

### 4.1. Required does not mean permanent storage

A field may be needed at processing time without needing long-term storage. For example, a shipping address is needed to complete delivery; afterward, the system may retain only status and minimal proof per policy.

### 4.2. Optional must be genuinely optional

Do not force users to supply optional fields by blocking the entire workflow. Do not silently convert optional fields into required ones via client-side validation or API contracts.

### 4.3. Derived data also needs assessment

Scores, segments, feature vectors, hashes, and aggregates can remain sensitive or allow re-linkage. Evaluate purpose, re-identification, and access similarly to source data.

## 5. Data collection inventory

An inventory makes visible where data is collected and why.

### 5.1. Recommended inventory fields

| Field | Content |
|---|---|
| Collection ID | Identifier for the collection point |
| Application/service | Collecting component |
| Purpose | Specific purpose |
| Source | Form, API, device, event, log, or vendor |
| Data elements | Actual fields |
| Classification | Sensitivity level |
| Necessity | Required, conditional, optional, or unjustified |
| Subject/tenant | Data subject or tenant |
| Owner | Business/data/technical owner |
| Validation | Schema, type, range, and rules |
| Recipients | Internal and external consumers |
| Storage | Stores, caches, logs, and backups |
| Location | Region/account/environment |
| Retention | Duration and deletion trigger |
| Access | Principals, roles, and policies |
| Evidence | DFD, schema, approvals, tests, and review date |

### 5.2. Inventorying implicit data

Do not inventory only form fields. Look for:
- IP addresses and device identifiers.
- Session IDs, cookies, and request IDs.
- Headers, URLs, and referrers.
- Crash reports and diagnostic dumps.
- Search terms and user behavior.
- Geolocation and telemetry.
- Support attachments and screen captures.
- Vendor enrichment and third-party lookups.
- Data inferred from joins or models.

### 5.3. Source of truth

Designate where purpose, owner, and retention are governed. If CMDB, service catalogs, schema registries, and privacy inventories diverge, establish a reconciliation process and deciding owner.

## 6. Mapping collection flows and trust boundaries

Every collection point must connect to the components that receive, process, store, or share the data.

~~~mermaid
flowchart LR
    U[User / Device] -->|Minimum required fields| I[Collection API]
    I --> V[Schema and necessity validation]
    V --> P[Purpose-bound processing]
    P --> D[(Minimal data store)]
    P -->|Reduced event| Q[Scoped event topic]
    Q --> A[Approved consumer]
    P -->|Redacted metadata| O[Observability]
    D --> R[Retention and deletion]
    X[Third-party service] -->|Approved fields only| P
    G[Governance and audit] --> I
    G --> P
    G --> Q
~~~

Actual DFDs should mark:
- Data elements and classifications.
- Sources and recipients.
- Trust boundaries and identities.
- Protocols and encryption.
- Copies and downstream consumers.
- Purpose, retention, and deletion behavior.

### 6.1. Collecting across multiple boundaries

A field may traverse browser, gateway, application, queue, analytics, and vendor. At each boundary, verify whether the recipient needs that field and is permitted to receive it.

### 6.2. Do not trust the "internal" label

An internal service or one in the same VPC does not automatically have a valid purpose or permission to receive data. Consumers must have a data contract and authorization.

## 7. Reducing data at the collection point

The most effective point is typically where data is first requested.

### 7.1. Forms and interfaces

- Ask only for fields serving the current function.
- Use conditional fields when business conditions arise.
- Avoid requesting date of birth, gender, home address, or government ID numbers if unnecessary.
- Do not re-request already held, still-valid data without reason.
- Explain the purpose for sensitive fields.
- Do not pre-select opt-ins for non-essential collection.
- Allow skipping optional fields without breaking the main workflow.

### 7.2. Progressive collection

Collect additional fields only when the user requests a feature requiring them. For instance, ask for a shipping address only when the user chooses delivery, not while merely browsing products.

### 7.3. Client-side is not the sole control

Hiding a field in the UI does not stop a client from submitting extra fields. The server must enforce schema allowlists and reject unsupported or unauthorized fields.

### 7.4. Do not collect solely for debugging convenience

Use synthetic data, canary values, and event metadata. Do not log full forms or request bodies into analytics merely to simplify troubleshooting.

## 8. Reducing data at the API boundary

API contracts must define permitted input and output fields.

### 8.1. Request schema allowlists

Accept only fields defined for the operation. Never bind raw JSON requests directly onto database entities.

Examples:
- Profile creation accepts only display name and required contact method.
- Prevent clients from submitting roles, tenant owners, internal statuses, or billing privileges.
- Reject unknown fields or handle them per explicit policy.

### 8.2. Response minimization

Use response DTO allowlists. Return only data needed by the client instead of serializing full database records or nested objects.

### 8.3. Field-level authorization

A user may be allowed to read an object without reading all of its fields. Check permissions for sensitive fields such as personal emails, payment references, or support notes.

### 8.4. Pagination and bulk responses

Cap page sizes, record counts, and exports. Endpoints returning excessive records facilitate scraping and exfiltration.

### 8.5. GraphQL and nested APIs

Restrict fields, depth, resolver scopes, and query cost. Prevent clients from expanding selection sets beyond authorized purposes.

## 9. Reducing data in events, queues, and integrations

Events are frequently consumed by more services than anticipated. Design minimal schemas and split events by purpose.

### 9.1. Event minimization

Instead of emitting an entire customer record, emit only:
- Event ID.
- Entity reference.
- Event type.
- Necessary timestamp.
- Minimized status or reduced value.
- Verified tenant context when needed.

### 9.2. Consumer-specific contracts

If a consumer needs detailed data, use an authorized API to fetch exact fields rather than broadcasting full records onto a shared topic.

### 9.3. Queue retention

Messages can linger after a workflow completes. Set retention, access policies, replay controls, and dead-letter handling according to data classification.

### 9.4. Webhooks

Send only necessary fields, authenticate receivers, sign payloads where appropriate, and limit replay. Do not send raw objects or secrets simply because a webhook consumer can parse them.

### 9.5. Third-party APIs

Use minimal request schemas and narrow credential scopes. Identify processors, subprocessors, regions, retention, deletion, and onward transfers.

## 10. Reducing data in logs, traces, and metrics

Observability is its own collection source. Logging raw payloads by default creates a new sensitive data store.

### 10.1. Structured logging

Log event type, outcome, component, request ID, and minimized identifiers. Avoid serializing whole objects or exception contexts containing payloads.

### 10.2. Redaction at source

Redact before sending to log collectors or SaaS platforms. Dashboard-side redaction does not erase data already ingested.

### 10.3. Trace attributes

Never place tokens, cookies, emails, or raw bodies into span attributes. Use random, non-identifying correlation IDs whenever possible.

### 10.4. Metric labels

Avoid labels containing user IDs, emails, account numbers, or high-cardinality identifiers. Use aggregates, buckets, and counts.

### 10.5. Debug mode

Debug logging requires approval, scope, expiration, and verification of shutdown. If payloads are needed for investigation, use redacted samples in a controlled environment.

### 10.6. Diagnostic bundles

Crash dumps, support bundles, and profilers can contain memory, environment variables, or request data. Restrict access, encryption, retention, and sharing procedures.

## 11. Reducing data in analytics and reporting

Analytics teams often want granular data to answer future questions. Define analytical objectives before sending raw data.

### 11.1. Aggregates instead of raw data

If a question only needs counts, ratios, or trends, send aggregates instead of individual records.

### 11.2. Coarsening

Reduce unnecessary precision:
- Exact timestamps to day or hour buckets.
- Exact locations to broader regions.
- Exact ages to age bands where appropriate.
- Exact amounts to value ranges.
- Full IP addresses to truncated forms where purpose allows.

### 11.3. Small-group risks

Aggregates can reveal individuals if groups are too small or joinable with external datasets. Apply thresholds, suppression, and re-identification reviews.

### 11.4. Analytics purpose

Every dataset needs an owner, consumers, purpose, classification, and retention. Never treat a data lake as an unbounded permanent dumping ground.

### 11.5. Model training and feature stores

Identify data lineage, training purpose, access, retention, model artifacts, and memorization/inference risks. Never feed raw personal data into training merely because the pipeline accepts it.

## 12. Masking, tokenization, and pseudonymization

When consumers do not need raw values, substitute less sensitive representations.

### 12.1. Masking

Obscure part of a value for display or processing, such as showing only the last four digits of an account reference. Display masking does not necessarily make stored data safer.

### 12.2. Tokenization

Replace raw values with tokens whose mappings reside in a separate service/vault. Protect the tokenization service, mapping store, and detokenization privileges.

### 12.3. Pseudonymization

Replace direct identifiers with pseudonyms. Data remains linkable if keys or auxiliary datasets exist.

### 12.4. Anonymization

Evaluate re-identification risks via uniqueness, linkage, granularity, and auxiliary data. Stripping names or hashing emails does not automatically render data anonymous.

### 12.5. Choosing techniques by use case

- Dashboards: aggregation or masking.
- Internal joins: scoped stable tokens with dedicated keys.
- Testing: synthetic data or controlled masked snapshots.
- Public reports: aggregates assessed for re-identification.
- Support: temporary reveal with approval and audit only if genuinely needed.

## 13. Data in development and test environments

Production data usually contains far more information than needed for testing.

### 13.1. Prefer synthetic data

Generate fixtures with realistic structure and distribution that do not represent real individuals. Synthetic data enables repeatable tests without copying customer records.

### 13.2. Masked data

If production-like data is required for testing, use only approved workflows, strip direct identifiers, evaluate re-identification, and restrict access/retention.

### 13.3. Environment separation

Separate accounts, networks, identities, keys, and secrets across dev/test/staging/production. Prevent test workloads from reading production data by default.

### 13.4. Developer workstations

Do not download raw production exports onto laptops or notebooks without specific purpose, approval, and controls. Prefer aggregate queries or fixtures.

### 13.5. Test artifacts

Screenshots, test reports, browser recordings, crash dumps, and CI artifacts can contain data. Enforce retention and access policies on them.

## 14. Identity, session, and security telemetry data

Security monitoring needs adequate signals without collecting credentials or redundant identifiers.

### 14.1. Authentication events

Log outcome, method, risk signals, principal reference, and timestamp. Never log passwords, OTPs, recovery codes, raw tokens, or session cookies.

### 14.2. Session data

Retain only session metadata required for lifecycle and security. Never log bearer tokens or store session secrets in analytics.

### 14.3. Device fingerprints

Assess necessity, stability, privacy impact, and retention. Never collect granular fingerprints solely because an SDK enables them by default.

### 14.4. IP and location

Define specific purposes such as abuse detection or network policy. Reduce precision or retention when raw values are unneeded long-term.

### 14.5. Audit and forensic data

Some events must be retained for investigations or policy compliance. Separate required audit metadata from business payloads; restrict access and retention rather than deleting blindly.

## 15. Data minimization in cloud and infrastructure

Cloud resources can automatically collect metadata, diagnostics, flow logs, and configuration snapshots.

Review:
- Cloud audit and activity logs.
- VPC/VNet flow logs.
- Load balancer access logs.
- Object access logs.
- Container stdout/stderr.
- Orchestrator events and admission logs.
- Cloud support bundles and diagnostic exports.
- Snapshots, backups, and replicas.
- Managed service telemetry.
- Resource tags, labels, and metadata.

### 15.1. Flow logs

Keep fields necessary for network detection and investigation. Identify accessors, retention, accounts/regions, and linkability of IPs to individuals or workloads.

### 15.2. Cloud diagnostics

Disable unnecessary diagnostics or limit categories. Never send payloads, environment variables, or secrets to vendor support outside scope.

### 15.3. Metadata

Never place secrets, tokens, PII, or sensitive information into resource names, tags, labels, or annotations.

### 15.4. Cloud inventory

Collect only metadata needed to identify resources, owners, exposure, and controls. Avoid copying full configurations containing secrets or internal details into inventory systems.

## 16. Data minimization in mobile, browser, and IoT

Client SDKs and devices can collect data beyond the primary purpose.

### 16.1. Browsers

Review cookies, local storage, IndexedDB, analytics SDKs, third-party scripts, referrers, and permissions. Never store sensitive data in browser storage unnecessarily.

### 16.2. Mobile SDKs

Inventory analytics, crash reporting, attribution, advertising, and push SDKs. Identify collected fields, permissions, destinations, and retention for each SDK.

### 16.3. Permissions

Request camera, microphone, contacts, location, or file permissions only when needed by a feature. Request contextually and allow declining if the use case is optional.

### 16.4. IoT and edge

Reduce raw sensor data if only events or aggregates are needed. Define local processing, buffering, retries, device identities, and offline retention.

### 16.5. SDK configurations

Never assume SDK defaults are appropriate. Disable unnecessary automatic collection, limit events, and verify network destinations.

## 17. Third-party processors and data sharing

Every new recipient expands the attack surface and data governance obligations.

Before sharing, determine:
- Legal entity and receiving service.
- Purpose and required fields.
- Processing, storage, backup, and support regions.
- Subprocessors and onward transfers.
- Authentication, encryption, and key ownership.
- Retention, deletion, and data return.
- Incident notification and auditing.
- Contracts/DPAs and policy approvals.
- Credential scope, rotation, and owner.

### 17.1. Never send full records

Build dedicated outbound DTOs/schemas per integration. Do not serialize internal entities and send whole objects to vendors.

### 17.2. Sandboxes

Use synthetic or masked data in sandboxes. Sandbox credentials, endpoints, and data stores must be isolated from production.

### 17.3. Ending an integration

Revoke credentials, delete copies per policy, update inventory, and verify the processor fulfilled deletion/return obligations.

## 18. Retention, deletion, and data lifecycle

Reducing collection must accompany managing existing stored data.

### 18.1. Retention schedule

For each data category, record:
- Purpose.
- Retention period or trigger.
- Legal/contractual requirements per policy.
- Owner.
- Storage and backup locations.
- Deletion method.
- Exceptions/legal holds.
- Evidence and review date.

### 18.2. TTL and automatic expiration

Use TTLs or lifecycle policies for sessions, temporary files, caches, exports, and events where suitable. Verify jobs actually run and alert when deletion fails.

### 18.3. Deletion propagation

Identify copies across:
- Primary databases.
- Replicas and caches.
- Search indexes.
- Queues and dead-letter queues.
- Analytics/lakes/warehouses.
- Exports and file shares.
- Third-party processors.
- Backups and archives.

### 18.4. Backup limitations

Immutable backups may expire on a schedule rather than supporting immediate per-record deletion. Document conditions, access restrictions, and mechanisms preventing deleted data from returning to production after restores.

### 18.5. Preserve required evidence

Audit or incident evidence may need retention per policy. Separate minimal evidence from raw data and apply appropriate access/retention bounds.

## 19. Access control after data reduction

Reduced data still requires proper access control.

- Separate roles by purpose and data classification.
- Restrict fields, tables, topics, buckets, and exports.
- Use dedicated workload identities.
- Enforce tenant and object-level authorization server-side.
- Separate storage administration rights from content reading rights.
- Use just-in-time access for support or forensic reveals.
- Review permissions periodically and when consumers change.
- Revoke access when purposes or integrations end.

### 19.1. Purpose-bound access

Consumers may access data solely within approved purposes. Never grant broad rights "in case it's needed later."

### 19.2. Data owner approval

Data owners confirm purpose and fields; security/platform owners assess technical controls. Approvals must log actor, scope, expiry, and evidence.

## 20. Minimal schema design and data contracts

Schemas enforce minimization technically.

### 20.1. Explicit schemas

Define fields, types, lengths, optionality, classifications, and purposes. Avoid free-form schemas allowing arbitrary properties.

### 20.2. Versioning

Adding a field requires reviewing purpose, consumers, classification, retention, and backward compatibility. Do not automatically broadcast new fields to all consumers.

### 20.3. Event contracts

Every event has an owner, producer, consumers, schema version, and field allowlist. Use schema registries or contract tests where appropriate.

### 20.4. Database schemas

Drop columns lacking purpose after checking dependencies and retention. Inspect indexes, materialized views, triggers, and stored procedures that might retain copies.

### 20.5. Default behavior

Do not automatically collect new fields simply because a schema allows them. Optional fields should default to uncollected unless justified by purpose.

## 21. Process for evaluating and removing redundant fields

### Step 1: Inventory

List collection points, fields, sources, consumers, stores, and copies.

### Step 2: Purpose mapping

Map each field to a purpose, owner, and business decision.

### Step 3: Necessity review

Ask whether the purpose can be achieved with:
- Fewer fields.
- Aggregated values.
- References/tokens instead of raw values.
- Lower-precision data.
- Synthetic data.
- Processing outcomes instead of raw inputs.

### Step 4: Dependency review

Locate code, queries, reports, integrations, models, and consumers using the field. Do not drop a column solely because a form stopped displaying it.

### Step 5: Risk and impact

Assess breaking changes, retention, audits, legal holds, downstream impacts, and customer impact.

### Step 6: Design migration

Stop new collection, migrate consumers, purge copies per policy, and set deprecation windows.

### Step 7: Verify

Verify the field is no longer collected, transmitted, or logged; confirm consumers still function.

### Step 8: Update inventory

Update schemas, DFDs, data catalogs, owners, retention, and evidence.

## 22. Example: minimizing a registration form

A service asks users to create an account to save a wishlist.

Initial design requested:
- Full legal name.
- Date of birth.
- Gender.
- Home address.
- Phone number.
- Email.
- Occupation.
- National ID number.

Purpose analysis showed the core feature requires only:
- Email or identity provider reference for login/contact.
- Credentials matching the chosen authentication method.
- Display name if required by the UI.
- Necessary consent/settings metadata per policy.

Other fields are requested only when a specific feature has a valid purpose. If the user selects shipping, the address can be collected during checkout rather than at account signup.

Outcomes:
1. Shorter forms.
2. Fewer sensitive fields in the database.
3. Fewer read permissions and field-level policies.
4. Less data appearing in logs and exports.
5. Smaller impact if accounts or databases are compromised.

## 23. Example: reducing data in telemetry

An API logged full request bodies and headers into tracing for debugging. Requests could contain emails, access tokens, session cookies, and payment references.

Redesign:
1. Define span attribute allowlists: route template, method, status, duration, and request ID.
2. Strip Authorization, Cookie, Set-Cookie, and raw bodies.
3. Use random correlation IDs.
4. Record only minimized business events.
5. Redact at instrumentation before the exporter.
6. Separate trace viewing rights from service admin rights.
7. Set retention and access reviews.
8. Test with fake canary tokens to ensure absence from logs/traces.
9. Inspect collectors, archives, and SaaS destinations.
10. Handle already-ingested data per incident/retention policy if real payloads are found.

## 24. Code example: request field allowlisting

Python example illustrating extraction of strictly permitted fields from a request:

~~~python
ALLOWED_FIELDS = {"display_name", "contact_email"}

def build_profile_input(payload):
    unknown = set(payload.keys()) - ALLOWED_FIELDS
    if unknown:
        raise ValueError("Unsupported fields")

    return {
        "display_name": validate_display_name(payload.get("display_name")),
        "contact_email": validate_contact_email(payload.get("contact_email")),
    }
~~~

This is a conceptual example. Add schema validation, authorization, error handling, and optionality rules. Never bind raw payloads directly onto entities or persistence models.

## 25. Code example: minimal event

~~~python
def build_order_event(order):
    return {
        "event_id": order.event_id,
        "event_type": "order.status_changed",
        "order_ref": order.public_reference,
        "status": order.status,
        "occurred_at": order.status_changed_at.isoformat(),
    }
~~~

Consumers needing deeper details must call an authorized API using a dedicated identity. Never emit customer profiles, addresses, credentials, or payment details onto status-only topics.

## 26. Measuring data minimization effectiveness

Do not measure solely by count of deleted fields. Measure change across the entire flow.

### 26.1. Suggested metrics

- Number of data elements with explicit purpose and owner.
- Ratio of required/conditional/optional/unjustified fields.
- Count of fields removed from request/response schemas.
- Count of raw payloads stripped from logs/traces.
- Count of consumers receiving reduced events instead of full records.
- Count of unnecessary copies/exports eliminated.
- Percentage of datasets with retention and deletion policies.
- Count of integrations narrowed by field.
- Count of fields without consumers during review cycles.
- Turnaround time for deletion and downstream cleanup.

### 26.2. Baseline

Record pre-change metrics by service, data class, and purpose. Never measure by collecting extra PII or creating raw logs.

### 26.3. Guardrail metrics

Track business errors, support contacts, failed workflows, and data quality after dropping fields. Minimization must not strip data genuinely needed for safety, auditing, or valid business operations.

### 26.4. Coverage

Measure the percentage of sources, APIs, events, logs, stores, and processors inventoried—not merely columns in the primary database.

## 27. Monitoring and detecting unexpected collection

### 27.1. Events to monitor

- New fields added to schemas/APIs.
- SDKs or integrations enabling new collection.
- New attributes appearing in logs/traces.
- New consumers subscribing to events.
- Spikes in exports or bulk reads.
- New datasets derived from raw data.
- Changes in retention or destinations.
- Public resources or cross-account shares.
- Optional fields becoming required.
- Data flowing to new regions or vendors.

### 27.2. Anomalous signals

- A service collects fields absent from its schema.
- Raw requests/responses appear in telemetry.
- Consumers receive extra fields without contract changes.
- Production data is sent to test/analytics sandboxes.
- An SDK changes its destination.
- Temporary files or exports fail to expire.
- Deletion jobs fail or downstream copies persist.

### 27.3. Safe auditing

Log collection ID, schema version, actor, source, destination, data category, and outcome. Do not log raw data values to prove minimization.

## 28. Incident response when collecting beyond purpose

When data is found to be collected or shared out of scope:

### Step 1: Scope the incident

Record collection point, fields, purpose, source, recipients, time window, environment, and volume.

### Step 2: Preserve evidence

Gather schemas, configurations, audits, log metadata, vendor transfer records, and deployment versions. Avoid copying raw payloads into tickets.

### Step 3: Containment

Per incident/change owners:
- Disable or restrict unneeded collection.
- Halt out-of-scope integrations/exports.
- Revoke credentials or consumer permissions if abused.
- Block unapproved destinations.
- Preserve evidence needed for investigation.

### Step 4: Assess copies

Identify which databases, caches, queues, logs, traces, analytics, backups, or processors received the data.

### Step 5: Determine obligations

Per policy, contracts, and applicable regulations, determine whether privacy/legal or customer review/notification is required. Do not guess obligations from field count alone.

### Step 6: Remediate

Reduce schemas, delete/mask excess data per policy, update retention, narrow access, and fix SDKs/telemetry.

### Step 7: Verify

Use synthetic/canary data to confirm fields are no longer collected or transmitted. Verify downstream systems and processors.

### Step 8: Lessons learned

Update inventories, DFDs, data contracts, review gates, owners, and monitoring.

## 29. Controlled data minimization testing process

### Step 1: Confirm scope

Document services, endpoints, SDKs, events, data stores, tenants, environments, test principals, and permitted actions.

### Step 2: Read-only inventory collection

Retrieve schemas, API contracts, telemetry configurations, data catalogs, consumer lists, retention rules, and processor metadata.

### Step 3: Purpose check

Reconcile every field against business purpose and owner. Flag fields lacking consumers or justification.

### Step 4: Request/response verification

Use synthetic fixtures to confirm servers accept only allowlisted fields and responses return only permitted fields.

### Step 5: Event and integration checks

Verify event payloads, webhooks, and vendor requests include only required fields.

### Step 6: Observability checks

Use fake canary values to search logs, traces, metrics, crash reports, and support bundles. Never use real tokens or PII.

### Step 7: Copy and retention checks

Inspect metadata of caches, exports, backups, and downstream datasets; verify TTL/deletion jobs.

### Step 8: Authorization checks

Verify principals access fields/datasets strictly within granted purpose and scope.

### Step 9: Regression checks

Confirm valid workflows still operate and necessary fields for safety, auditing, or business operations remain intact.

### Step 10: Record evidence

Record collection ID, schema version, canary identifier, consumers, test outcomes, and timestamps. Do not store raw data.

## 30. Examples of read-only verification commands

The commands below illustrate schema and metadata inspection in approved environments. Replace placeholders with valid names; never dump records or payloads.

List PostgreSQL column names and data types:

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'APP_SCHEMA'
  AND table_name = 'PROFILE';
~~~

List table access grants:

~~~sql
SELECT grantee, table_schema, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'APP_SCHEMA';
~~~

Locate schema fields in the repository:

~~~bash
rg -n "contact_email|date_of_birth|device_fingerprint" src config
~~~

Check change status of data contracts:

~~~bash
git status --short --branch
~~~

Review schema diffs before review:

~~~bash
git diff -- src/
~~~

Inspect Deployment metadata without reading Secret values:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o wide
~~~

Commands can reveal schema names, tables, fields, namespaces, or internal structures. Review output before sharing. Never run full-table `SELECT`s, bucket exports, queue dumps, Secret reads, or production schema changes during read-only inventory steps.

## 31. Common mistakes

**Collect first, find purpose later:** data persists indefinitely because no one owns deletion decisions.

**One schema for all workflows:** users must supply fields irrelevant to the feature being used.

**Assuming optional is sufficient:** optional fields can still be collected automatically by SDKs or backends.

**Minimizing forms only:** APIs, logs, events, caches, and vendors may still collect full data.

**Serializing full entities:** responses or events leak internal fields beyond purpose.

**Hashing and calling it anonymous:** data remains linkable or brute-forceable across small value spaces.

**Redacting solely at the dashboard:** raw data has already reached the collector or vendor.

**Using production data for testing:** creates unnecessary copies and recipients.

**Not inventorying SDKs:** third-party SDKs may collect device or behavioral data by default.

**Retaining all telemetry indefinitely:** observability becomes a sensitive data store.

**Deleting from the database while forgetting downstream:** caches, queues, exports, backups, and processors keep copies.

**Removing needed audit data:** minimization does not mean dropping security evidence or valid obligations.

**Ignoring consumers:** dropping a field can break integrations or trigger unsafe fallbacks.

**Lacking an owner:** nobody owns purpose, retention, and exception decisions.

## 32. Data minimization review checklist

- [ ] Every collection point has a purpose and owner.
- [ ] Data elements are inventoried and classified.
- [ ] Fields are categorized as required, conditional, optional, derived, or unjustified.
- [ ] Purposes are sufficiently specific with explicit consumers.
- [ ] No fields are collected "just in case."
- [ ] Forms request only data needed for the current workflow.
- [ ] Servers enforce request schema allowlists.
- [ ] API responses use DTO/field allowlists.
- [ ] Object-level and tenant authorization are enforced.
- [ ] Events/queues contain only fields consumers need.
- [ ] Webhooks and third-party requests use minimal outbound schemas.
- [ ] SDK/browser/mobile/IoT collection is inventoried.
- [ ] Logs/traces/metrics exclude raw payloads and secrets.
- [ ] Redaction occurs before data leaves the source.
- [ ] Analytics uses aggregated/coarsened data where suitable.
- [ ] Masking/tokenization/pseudonymization are not confused with anonymization.
- [ ] Development/testing prioritizes synthetic data.
- [ ] Cloud diagnostics and flow logs have purpose, scope, and retention.
- [ ] Caches, exports, temporary files, and support bundles have TTLs.
- [ ] Backups, replicas, and downstream copies have lifecycles.
- [ ] Processors, subprocessors, regions, and onward transfers are reviewed.
- [ ] Retention and deletion schedules are defined.
- [ ] Deletion propagation is tested.
- [ ] Necessary audit evidence is retained in a controlled manner.
- [ ] Schema changes undergo necessity and privacy/security review.
- [ ] Collection outside schemas or purposes triggers alerts.
- [ ] Metrics measure coverage and field reduction without collecting extra PII.
- [ ] Exceptions have owner, scope, expiry, and compensating controls.
- [ ] Data inventory, DFDs, and data contracts are updated.

## 33. Conclusion

Data minimization shrinks the attack surface by limiting the amount of data, fields, copies, recipients, and access rights a system must protect. Sound decisions begin with a specific purpose, identify genuinely necessary fields, and enforce allowlists at collection/API boundaries. Reduction must cover events, queues, logs, traces, metrics, analytics, caches, backups, SDKs, cloud diagnostics, and third-party integrations.

Remaining data still requires classification, identity, authorization, encryption, retention, and auditing. Masking, tokenization, and pseudonymization have limitations; never assume they render data anonymous. When removing fields, verify dependencies and deletion propagation so copies do not persist out of control. Synthetic/canary tests and periodic inventories prove actual collection aligns with purpose and surface newly added data outside process.

## Key terms to remember

- **Data minimization:** collecting, using, transmitting, and storing only data required for a purpose.
- **Purpose limitation:** restricting data processing to defined purposes.
- **Data inventory:** catalog of fields, sources, consumers, owners, locations, and lifecycles.
- **Collection point:** point where the system receives or generates data.
- **Data element:** an individual data field or attribute.
- **Required field:** field essential to fulfill a purpose.
- **Conditional field:** field needed only when a business condition arises.
- **Derived data:** data computed from other data.
- **Data contract:** schema and exchange rules between producer and consumer.
- **Data minimization at source:** reducing data right where it is collected or generated.
- **Masking:** obscuring part of a value during display or use.
- **Tokenization:** substituting original values with tokens backed by protected mappings.
- **Pseudonymization:** replacing direct identifiers with pseudonyms while preserving potential re-linkage.
- **Anonymization:** processing to reduce identifiability according to applicable criteria.
- **Data lineage:** origin, transformations, and downstream consumers.
- **Retention:** duration and conditions of storage.
- **Deletion propagation:** propagating deletions across caches, queues, indexes, replicas, and downstream copies.
- **Synthetic data:** fabricated data used for testing.
- **Canary value:** identifiable fake value used to trace data flows.
- **Least privilege:** granting solely the minimum required permissions.
