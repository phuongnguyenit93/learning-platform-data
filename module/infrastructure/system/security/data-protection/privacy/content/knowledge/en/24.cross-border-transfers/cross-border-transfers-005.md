# Regional Data Segregation

> **Chapter:** Cross-Border Data Transfers  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle: purpose definition, collection minimization, transparency notices, exercising rights, sharing controls, retention, deletion, and impact assessments. This lesson focuses on **designing technical and governance boundaries so that data is stored, processed, accessed, copied, and transferred across regions within genuinely assessed scopes**.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **data residency**, **data localization**, **data sovereignty**, **regional segregation**, and **cross-border transfer**; avoid equating a cloud provider’s region label with full compliance across all obligations.
2. Map **source data, derived data, identifiers, metadata, logs, queues, caches, backups, DR, AI/OCR, support tools, and providers** by storage location, processing location, and accessor location.
3. Design **home regions by tenant or data category**, routing policies, primary storage zones, permission boundaries, encryption and key management, plus controlled exceptions.
4. Distinguish **data plane and control plane**, thereby detecting personal data flows that may escape designed boundaries via auth, analytics, telemetry, CDNs, monitoring, and remote access.
5. Handle **multi-region high availability**, failover, recovery, migrations, event replay, vendors/subprocessors, and synchronization without replicating all personal data by default.
6. Build **data contracts and region policies** enforceable at APIs, jobs, storage, networks, IAM, and CI/CD, while logging verifiable evidence without creating additional sensitive data stores.
7. Design **positive, negative, and failure tests** to prove regional boundaries operate during normal usage, errors, retries, and DR drills.
8. Apply to a **multi-tenant learning management system case study**, evaluating options, residual risks, and GO/NO-GO conditions.

## 1. Opening Scenario: Data “Placed in Region A” Yet Still Leaves Region A

An online learning platform serves multiple schools. Per assessed business requirements, learner data of **School A** must be processed within a defined regional scope, except for separately assessed and authorized exception flows.

The engineering team deploys:

- Database and object storage in **Region-A**.
- Primary API and learner admin interface in **Region-A**.
- A `home_region=region-a` field on each tenant.
- Cloud configuration displaying “Primary region: A.”

The product team concludes: “School A’s data never leaves Region-A.”

Meanwhile:

1. API error logs containing emails and request bodies ship to an observability service in **Region-B**.
2. An operations support tool in **Region-C** receives gradebook screenshots and ticket transcripts.
3. A scheduled analytics job copies the learning progress table into a warehouse in **Region-B**.
4. DR replicas of object storage are configured to replicate to **Region-D**.
5. Support staff from multiple countries can access detailed records via the admin console.
6. An AI ticket-summarization service receives context with names, emails, and grades from an out-of-region RAG system.
7. Redis caches and retry queues retain data in old regions after a tenant changes processing locations.

**A DB placed in Region-A is a useful technical fact, yet insufficient to conclude there is no cross-region processing or transfer.**

A proper design must answer:

> Which category does the data belong to? Who has authority to decide geographic scope? Which components hold originals, copies, or inferred content? Where can data travel via automated systems, staff, and providers? Which cases are permitted out-of-region, under what conditions? Is there evidence that controls are actually working?

**Key point:** regional segregation is a **verifiable set of processing boundaries**, not merely a database attribute or a region-picker dropdown.

## 2. Foundational Terminology: Easily Confused Concepts

### 2.1. Concept Comparison

| Concept | Focus | Does Not Automatically Prove |
| --- | --- | --- |
| **Data residency** | Where data is stored/placed per design, contract, or operations | That all processing, remote access, logs, backups stay there |
| **Data localization** | Specific rules/conditions may require storage or processing in a designated location | That the same rule applies to all data, industries, and countries |
| **Data sovereignty** | Influence of laws, jurisdiction, and control rights in context | That simply placing a server in one country solves all issues |
| **Regional segregation** | Separating data and processing paths across regions per policy | That accessors, subprocessors, or derived data need no review |
| **Cross-border transfer** | Activity of transferring or granting access to data across borders under applicable legal concepts | That it occurs only when a physical database copy runs |
| **Tenant isolation** | Preventing mixing of data and permissions across customers/tenants | That all flows from a tenant stay out of other regions |
| **Data minimization** | Processing only data appropriate and necessary for the purpose | That all transfer conditions are automatically met |
| **Encryption** | Reducing unauthorized access risk depending on key design and processing | That every transmission is lawful or not a transfer |

**Legal note:** exact definitions and obligations depend on each legal system. An architecture should describe **technical events** such as storing, retrieving, replicating, granting access, and forwarding first; competent departments then evaluate which events constitute a data transfer and which mechanisms must apply.

### 2.2. What Boundary Is a “Region”?

The word **region** in documentation may refer to:

- A country or legal jurisdiction.
- A commercial geographic area such as APAC/EMEA.
- A provider’s cloud region.
- A group of multiple zones/data centers.
- An organization-defined storage area.
- An internal organizational scope or a tenant.

These boundaries **do not necessarily coincide**. For instance, a cloud region is an infrastructure deployment unit, yet staff may access from multiple locations and the provider may use a control plane, logs, or subprocessors elsewhere.

Design documentation should state explicitly:

> **`region_id` is an internal policy label bound to an approved list of locations, environments, data classes, and processing conditions**, not a legal conclusion drawn from a character string.

### 2.3. Personal Data in Partitioned Architectures

It is not only emails, full names, IDs, and scores that need review. Fields still potentially linkable to individuals include:

- Account IDs, student IDs, tenant/user relationships.
- IPs, device IDs, session/correlation IDs, and usage events.
- Observational data, evaluation profiles, or predictive labels.
- Tokens holding identifying info or JWT claims.
- Logs, URLs, object keys, filenames, and metadata.
- Embeddings, transcripts, OCR text, and error payloads.
- Aggregated tables with small groups or combinable queries allowing inference back to an individual.

**Do not assume hashed, pseudonymized, or aggregated data is anonymous**, especially if the recipient can link it via keys, mapping tables, or auxiliary sources.

## 3. Defining Regional Requirements Before Selecting Architecture

### 3.1. Four Requirement Layers to Distinguish

| Layer | Question | Typically Involved Owners |
| --- | --- | --- |
| **Law/regulation** | What storage, transfer, access, processing, or dossier conditions actually apply? | Legal/Privacy |
| **Contract/customer** | What processing-location commitments and negotiated exceptions apply? | Legal, Procurement, Account owner |
| **Internal policy** | What risk tolerance leads the org to limit regions or data categories? | Governance, Security, Data owner |
| **Architecture/engineering** | Along which paths can the system enforce and prove region limits? | Platform, SRE, Data, Engineering |

Do not infer a general statutory duty from “the customer wants data in country X.” Clarify whether the requirement covers **storage, compute, backups, support, remote admin, logs, subprocessors, and DR**, or only a subset specified in the contract.

### 3.2. Example of an Unclear Requirement

> “Vietnamese learner data must stay in Vietnam.”

Ask the competent authority approving the requirement:

- Does “learner data” include accounts, grades, submissions, support tickets, logs, and analytics?
- Does “in Vietnam” mean primary storage, processing of all copies, or also restricting staff remote access?
- Where must backups and DR reside?
- When sending emails, processing payments, anti-fraud, OCR, or AI, which exceptions are permitted?
- Does a traveling learner accessing data affect the scope?
- Are there separately assessed cross-region flows with protective conditions and accountability?
- Must it be verified against law, contracts, or both, and as of what effective date?

These are questions **to clarify and record decisions**, not implying every case forces the exact same solution.

### 3.3. Applicable Rules Cannot Be Inferred from Nationality or IP Location

A learner holding nationality A may live in country B, enroll in a course at school C, and use the app from network D. Assessment must consider proper factors per real rules such as **party roles, place of operations, data subjects, purposes, contracts, and where recipients process**.

Do not assert on your own:

- All data of users from country A **must always** be stored only in country A.
- Storing data in the EU **automatically satisfies all of GDPR**.
- Transferring data to another country **is always prohibited**.
- Using country A’s cloud region **automatically eliminates** all data transfer activities.

Transfer laws can change over time. Vet effective texts, sectors, activities, and obligations **at deployment time**.

### 3.4. Requirements Must Be Verifiable

An unhelpful requirement:

> “The system has good data residency compliance.”

A testable specification example:

> “For profile, grade, and submission data of tenants with `home_region=R-A`, sources and derivatives in category `PERSONAL_LEARNING` must use storage and processing locations within the approved list for R-A. No automatic failover or replication to another region is permitted unless the flow is separately assessed; every exception must carry a flow ID, owner, purpose, duration/conditions, and reconciliation method.”

**This is a hypothetical design requirement**, not a claim that law demands this exact wording. Before execution, translate R-A into specific locations, systems, recipient roles, data types, exceptions, and corresponding evidence.

## 4. Classifying Data Before Partitioning

### 4.1. Which Data Needs Regional Constraints?

| Data Category | Examples | Partitioning Questions |
| --- | --- | --- |
| **Identity/profile** | Email, name, learner info | Storage location of identity tables and auth mechanism? |
| **Learning records** | Grades, progress, submissions, evaluations | Storage, compute, analytics, and aggregated copies? |
| **Uploaded documents** | Certificates, ID photos, support files | Raw files, previews, OCR, metadata, and file scanners? |
| **Communications** | Emails, chats, notifications, transcripts | Sending channels, providers, copy storage locations? |
| **Operational data** | Logs, metrics, traces, error reports | Contain user IDs, IPs, payloads, or URLs? |
| **Security/audit** | Access logs, alerts, permissions, and events | Contain personal data; who queries remotely? |
| **Derived/AI data** | Embeddings, model outputs, feature stores | Use identifying context and auxiliary systems? |
| **Credentials/keys** | Sessions, tokens, KMS keys, secrets | Storage regions, key usage rights, decryption locations? |
| **Backup/DR** | Snapshots, archives, WAL, object versions | Secondary copies outside assessed scope? |
| **Temporary artifacts** | Queues, caches, ETL staging, exports | Where created and when does lifecycle terminate? |

Not every field needs identical partitioning. Yet every decision must stem from **purpose, risk, obligations, and data type**, not table names alone.

### 4.2. Classify by Purpose and Linkability

A **mail-sending event ID** may need storage in another region to receive vendor status callbacks, yet if linked to an account via a mapping table, it may remain personal data in an applicable context.

An **aggregated report** is not automatically exempt from review if filtered down to a class with one learner or a rare combination of values.

A **debug log** can hold more sensitive data than the source profile if it captures tokens and request bodies.

Thus, data inventories should track **sensitivity, re-identifiability, regional scope, and lifecycle** for both source records and derivatives.

### 4.3. Do Not Reduce Privacy to Choosing a Database

Placing the database in the right region still violates scope if:

- Support agents export CSVs to devices in unapproved regions.
- Dashboards in another region run queries fetching identifying data.
- Failing APIs ship raw payloads to global monitoring.
- Uploaded files undergo OCR at an out-of-region vendor.
- A decryption key is granted to an out-of-scope service.
- Backfill jobs push into a shared warehouse.

Segregation requires evaluating the **end-to-end data path**.

## 5. Mapping Where Data Exists and Where Data Is Accessed

### 5.1. Three Geographic Cross-Sections

A dataset may have:

1. **Location at rest:** where do primaries, snapshots, backups, and storage caches reside?
2. **Location of processing:** where do code, services, ETL, models, indexing, and content scanning process content?
3. **Location of access/disclosure:** from where can staff, customers, vendors, or systems view, retrieve, download, or receive data?

These three cross-sections relate yet **do not overlap identically**.

### 5.2. Example Learning Request

~~~~mermaid
flowchart TD
    U[Learner / application] --> ROUTE[Global entry & region resolver]
    ROUTE --> A_API[API in Region-A]
    A_API --> A_DB[(Learner DB Region-A)]
    A_API --> A_OBJ[(Object storage Region-A)]
    A_API --> A_QUEUE[(Queue and cache Region-A)]
    A_API --> A_LOG[Logs/traces in Region-A]
    A_QUEUE --> A_JOB[Processing worker Region-A]
    A_JOB --> A_DB
    A_JOB --> OUT{Outbound policy check}
    OUT -->|Flow with approved scope| V[Vendor endpoint per separate flow]
    OUT -->|Not approved| STOP[Deny and report status]
    A_DB -.-> DR[DR/backup only per approved policy]
    A_LOG -.-> MON[Monitoring aggregation: scope check needed]
    V -.-> SUB[Subprocessor: processing chain check needed]
~~~~

Dashed lines in the diagram indicate **paths often overlooked requiring assessment**; they do not assert that DR, monitoring, or vendors always sit out of region. For flows without vendors, do not invent new transfers.

### 5.3. Decision-Grade Data Lineage

| Node | Data Category | Storage Location | Processing Location | Potential Onward Recipients/Systems | Status |
| --- | --- | --- | --- | --- | --- |
| N1 — Profile DB | Learner profiles | Region-A | API/DB Region-A | Support API, analytics pipeline | Needs verification |
| N2 — Quiz DB | Grades and submissions | Region-A | Scoring job Region-A | BI/warehouse | Needs mapping |
| N3 — Upload object | PDFs/images | Region-A | Scanner/OCR per flow | Vendor if approved | Pending review |
| N4 — Event queue | Reference IDs, event payloads | Region-A | Worker Region-A | Retry/DLQ | Needs retention |
| N5 — Log trace | IPs, IDs, error metadata | Assumed Region-A | Monitoring vendor? | On-call/support | Pending inspection |
| N6 — BI | Derived progress tables | Unconfirmed | ETL/analytics | Analysts, exports, reports | **Unknown** |
| N7 — Backup | Snapshots/WAL | Unconfirmed | Restore/DR | Admin/backup vendor | **Unknown** |

Do not mark **Unknown** rows as PASS merely because the table lacks data. They are **investigation/reconciliation tasks** needing owners and verification methods.

## 6. Home Region Models by Tenant, Subject, and Dataset

### 6.1. What Is a Home Region?

A **home region** is a reference to the designated default processing region for a tenant, subject, or data category per policy. It should reside in a **trusted state source** and be used to:

- Route APIs and jobs.
- Select appropriate storage/databases.
- Constrain identities/roles and service credentials.
- Enforce creation rules for backups, analytics, logs, and queues.
- Prevent out-of-scope replication or export actions.
- Support verification of the proper processing location.

**Never let clients self-assert `home_region` in requests and gain access to data via that label.** Region policies must be resolved from an authorized source and enforced at the server/resource.

### 6.2. Mapping Options

| Option | Advantage | Limitations to Govern |
| --- | --- | --- |
| **One home region per tenant** | Easy to bind to B2B contracts and boundaries | Multi-region tenants, users switching tenants, cross-school shared data |
| **One home region per subject** | Flexible when users belong to multiple services | Conflicts when data is shared/determined by multiple parties |
| **Per dataset/data category region** | Separates profiles, logs, aggregates, and sensitive records | Complex data lineage and policies |
| **Single global region across product** | Simple operations | Hard to meet multi-region conditions and redundancy |
| **Multi-region per flow policy** | Enables resiliency and justified cross-region use cases | Easy drift without controls and reviews |

No single choice fits every product. Define **the authoritative source, cases where data spans multiple subjects, separation logic, consistency, and region migrations**.

### 6.3. Example of `home_region` by Tenant

Suppose:

- Tenant School A has `policy_ref=REGION-POLICY-A`.
- Tenant School B has `policy_ref=REGION-POLICY-B`.
- An instructor validly teaches at both A and B.

That instructor may access each school’s data **per respective permissions, purposes, cases, and data regions**, never merging grades and submissions of both tenants into one global database just because of a shared email.

If an inter-school analytics use case arises, vet **a new data flow**, suitable data granularity, aggregation/minimization mechanisms, and recipient rights.

### 6.4. Region Does Not Replace Tenant Isolation

Two tenants both in Region-A still require strict authorization: right actor, resource, operation, tenant, and purpose. Region policy answers **where**, tenant isolation answers **whose**, and purpose limitation answers **why**.

A check comparing only `source_region=dest_region` could still let Tenant A’s data leak to Tenant B in the same region. Multiple combined checks are required.

### 6.5. Multi-Subject Shared Data

Group chats, group assignments, class rosters, or leaderboards may contain data of multiple people under different scopes. Do not automatically pick the **uploader’s** region and assume all conditions are satisfied.

Define clearly:

- Who decides the purpose of the shared dataset?
- Which subjects/tenants are involved?
- Can data be partitioned by tenant, group, or expose only aggregated outputs?
- Which rights and conditions apply when data is shared?
- If multiple policies conflict, which authority decides?

There is no simple “pick the strictest region” rule covering all cases, because **access rights, processing rules, and contracts may differ substantively rather than sitting on one high/low scale**.

## 7. Data Plane and Control Plane Architecture

### 7.1. Data Plane

The **data plane** comprises components directly storing, reading, transforming, or transferring business data:

- Application APIs, workers, and batch jobs.
- Databases, search indexes, object storage.
- Message brokers, caches, ETL, and warehouses.
- OCR, speech-to-text, AI inference, and embedding/vector stores.
- Log pipelines if logs contain personal data.
- File exports, support tools, and vendor integrations.

Each component needs a region policy matching **actual data**, not just a “backend service” label.

### 7.2. Control Plane

The **control plane** manages configuration, identities, policies, deployment, and monitoring:

- Identity providers, SSO, IAM directories.
- Tenant registries and region resolvers.
- KMS/secret management and key metadata.
- CI/CD, infrastructure as code, orchestration.
- Centralized monitoring, incident response.
- Billing, service directories, deployment metadata.

A global control plane may manage multiple regional data planes, yet you must classify **which control-plane data still relates to individuals** and what actually passes through it.

### 7.3. Risks from a “Metadata-Only” Control Plane

Metadata can contain:

- User IDs paired with IP addresses.
- Bucket/filenames containing learner or school names.
- Request URLs containing record IDs.
- Tenant names and processing locations hinting at personal relationships.
- Error/policy details tied to a subject.
- Access tokens, API keys, or traces holding request bodies.

Do not treat all metadata as non-personal. Apply **minimization design and field-level classification** to the control plane just like the data plane.

### 7.4. Global Directory Can Be Bounded

One approach is keeping a **region resolver** holding only:

- Minimal tenant references.
- Region policy references and state/version.
- Endpoint configs containing no detailed profiles.

User profiles, grades, and submissions stay in regional data planes. Even then, tenant references may link to individuals or organizations; vet resolver storage, read permissions, logs, and lifecycle.

### 7.5. Example Topology Partitioning

~~~~mermaid
flowchart TB
    CTRL[Minimal control plane: tenant-policy registry] --> RA[Region A gateway]
    CTRL --> RB[Region B gateway]
    RA --> AAPI[API/worker A]
    AAPI --> ADB[(DB A)]
    AAPI --> AOBJ[(Object A)]
    AAPI --> AQ[(Queue/Cache A)]
    AAPI --> ALOG[Observability A]
    RB --> BAPI[API/worker B]
    BAPI --> BDB[(DB B)]
    BAPI --> BOBJ[(Object B)]
    BAPI --> BQ[(Queue/Cache B)]
    BAPI --> BLOG[Observability B]
    AAPI --> EA{Cross-region egress policy}
    BAPI --> EB{Cross-region egress policy}
    EA -->|Approved flow| BRIDGE[Scoped exchange + audit]
    EB -->|Approved flow| BRIDGE
    EA -->|Not approved| BLOCKA[Deny / review]
    EB -->|Not approved| BLOCKB[Deny / review]
~~~~

**Note:** These two egress paths do not mean any data may traverse the bridge. Every flow must bind purpose, data class, subject/tenant, destination, safeguards, and separate conditions.

## 8. Partitioning Compute, Databases, and Object Storage

### 8.1. Compute Layer

Even if the DB is in Region-A, a worker running in Region-B can query data remotely and process content in B. Therefore:

- Define **execution regions** for APIs/workers touching data.
- Constrain schedulers from automatically placing jobs into other regions.
- Check autoscaling, serverless default regions, and multi-region deployments.
- Bind service accounts and network permissions to regional resources.
- Inspect worker startup logs, crash dumps, and APM.
- Inspect admin shells/notebooks/ad hoc query paths.

### 8.2. Databases and Storage

Do not check only the primary instance’s region property. Inspect:

| Item | Questions |
| --- | --- |
| **Primary data** | Where do source tables and objects reside, and which account/project manages them? |
| **Read replicas** | Which replication is auto-enabled; inside or outside scope? |
| **Multi-AZ** | Which physical locations and policy boundaries do zones fall under? |
| **Object versioning** | Where are old versions kept and under what lifecycle? |
| **Database WAL/CDC** | Do change streams or replication logs cross to other regions? |
| **Snapshots/automated backups** | Where created by default? Copied to other accounts/regions? |
| **Cross-region analytics** | Do warehouse/search connectors read source data externally? |
| **Temporary files** | Where do ETL temp tables, spill-to-disk, and scratch buckets live? |
| **Search indexes** | Do full-text and vector indexes hold out-of-region copies? |
| **Restore target** | During recovery, to which region is data restored? |

### 8.3. Data Locality Is Not Just Network Path

If compute A calls compute B’s API and passes personal content, that is a **processing/receiving flow** requiring scope evaluation, even if the DB is not copied.

Conversely, if a user in another country accesses their own account from a personal device, legal and architectural classification may differ from an organization **transferring data to a third-party provider**. Do not equate the two; record data flows and assess under applicable rules.

### 8.4. Isolation Options

| Model | Advantage | Primary Risk |
| --- | --- | --- |
| **Dedicated account/project per region** | Limits blast radius, eases cloud resource inventory | Cross-account roles and shared tooling can create bypasses |
| **Dedicated cluster per region** | Separates compute and storage per region | Control planes, logs, and registries may stay shared |
| **Shared cluster with region tagging** | Lower cost/ops overhead | Harder to prove physical/logical segregation and scheduler limits |
| **Single DB with region column** | Schema-level simplicity | Does not stop data in the same DB from being processed/replicated out of scope |
| **Database per tenant** | Clear tenant boundary | Many instances and migrations; does not solve vendors/logs |
| **Dataset/field regional policy** | Flexible for data with varying conditions | Demands strong data lineage, ABAC, testing, and governance |

No model is self-sufficient. Verify **resources, IAM, networking, orchestration, logging, restore, and vendors**.

## 9. Routing Users and APIs by Region

### 9.1. Do Not Use Current Location to Replace Home Region

A learner of School A may access from various countries while traveling. If the system uses current GeoIP to automatically move all data to the nearest region, it risks **moving or processing outside the tenant’s policy**.

GeoIP can optimize latency or supply risk signals for vetted purposes, **not act as the sole source of truth deciding where data is processed**.

### 9.2. Trusted Routing Workflow

1. Receive request at an approved entrypoint.
2. Verify identity/tenant and apply rate/abuse controls appropriately.
3. Look up **home-region policy from a trusted source**.
4. Select an endpoint in the region satisfying the active policy.
5. At the resource, re-verify actor, tenant, subject, action, and purpose.
6. If the resolver fails or policy is unclear, do not silently route to another region to “preserve uptime.”
7. Record minimal audit logs for policy decisions and outcomes; avoid putting profiles into global logs.

### 9.3. Avoid User-Controlled Region Overrides

Dangerous anti-pattern:

> Client sends `region=region-b` and the backend switches the personal-data query to B solely by reading that parameter.

Client parameters may be **endpoint hints** but never authority. Authorization and regional policies must be enforced at the server/adapter/source, not just the front end.

### 9.4. Hard Edge Cases

- User holds permissions across two tenants with two different home regions.
- One request loads data across multiple classes spanning multiple tenants.
- An organization changes region due to contracts or approved decisions.
- A certificate bundle contains learner and instructor data across scopes.
- Support staff must view tickets across multiple regions.
- A notification must go through a provider lacking an endpoint in the desired region.

Solutions include **splitting requests, evaluating scope per dataset, or using separately conditioned sharing flows**. Never pick a “global” region to paper over conflicts.

## 10. Networking, IAM, and Encryption Keys by Region

### 10.1. Network Boundaries

Controls may include:

- Allowing service identities to connect only to approved endpoints.
- Separating networks, accounts, projects, and routing per policy.
- Egress allowlists by destination, protocol, and flow.
- Auditing cross-region VPC peering, private links, and endpoint services.
- Protecting transit channels with proper configurations.
- Detecting connections to regions/endpoints absent from inventory.
- Governing admin access, bastions, and remote support paths.

**An allowed domain/IP list alone is insufficient** to know which JSON, person, tenant, or purpose is being transferred. Combine with data contracts and authorization.

### 10.2. IAM by Source, Duty, and Region

A service account reading every bucket in every region breaks boundaries even if the app normally calls only one bucket.

Permissions should constrain:

- Principal/service and duty group.
- System, action, resource.
- Tenant, dataset, purpose, and region where technically supported.
- Temporary access conditions or support cases.
- Ability to create replicas/exports, alter KMS policies, or enable cross-region logging.
- Authority to grant permissions and audit IAM changes.

Strong authentication via SSO/MFA does not prove a user is allowed to **view data from all regions**.

### 10.3. KMS and Where Keys Are Used

Encryption reduces unauthorized access risk, yet examine:

| Component | Must Verify |
| --- | --- |
| **Key material** | Where are keys generated, held, replicated, and backed up? |
| **KMS service** | Where are key management and cryptographic functions hosted? |
| **Decrypt operation** | Who can decrypt, and where does that service run? |
| **Key policy** | Which principals, scopes, actions, and delegations are allowed? |
| **Key rotation** | Upon rotation/revocation, how are old data and backups decrypted? |
| **Cross-region keys** | Are there aliases, replicas, integrations, or cross-region mechanisms? |
| **Vendor access** | Can the vendor access plaintext or keys to decrypt? |

**Keeping keys in Region-A does not prove plaintext is never processed in B.** If worker B is allowed to call decrypt and receive plaintext, that processing path requires review.

### 10.4. Bring Your Own Key Does Not Guarantee Localization

BYOK/HYOK or customer-managed key models can increase certain controls, yet do not automatically resolve:

- Where data is decrypted/processed.
- Who or which systems can invoke keys.
- Telemetry/logs containing plaintext.
- Where backups and subprocessors store copies.
- Data transfer obligations.

Inspect **execution paths**, permissions, and evidence appropriate to each model.

## 11. Logs, Monitoring, and Cross-Region Operational Data

### 11.1. The Hardest Area to Spot

An app may have a policy storing profiles/grades in Region-A while using a global monitoring SaaS. Because logs are “just operational,” the deployment team omits them from the data inventory.

On errors, logs may hold:

- Emails, IPs, user IDs, session IDs.
- Request paths containing `learner_ref`.
- Request/response bodies or headers.
- Filenames, object keys, and signed URLs.
- Error contexts containing grades or submission contents.
- Mis-logged tokens, cookies, or credentials.

These must be assessed for **privacy and regional scope**, even though their source is telemetry.

### 11.2. Design Data Reduction Before Aggregation

1. Define allowed log schemas by purpose.
2. Strip tokens, cookies, raw payloads, and PII-bearing URLs at source.
3. Use lifecycle-appropriate correlation IDs instead of persistent global IDs when unneeded.
4. Keep detailed logs in valid regions if required; aggregate only **minimized, vetted metrics** when shipping to central systems.
5. Restrict locations and support permissions querying logs.
6. Inspect crash dumps, traces, alert payloads, incident tickets, and notifications.
7. Test error paths, retries, batches, and debug flags.

### 11.3. Can Global Monitoring Use Minimized Data?

Consider aggregating:

- Request counts by service and time bucket.
- Error rates of an endpoint without subject IDs.
- Latency and operational status.
- Pending job counts by region when counts do not expose overly small groups.

Yet **metrics can still be personal data in specific contexts** if labeled by user, IP, or a single-person tenant. Assess cardinality, traceability, and purpose.

### 11.4. Auditing Remote Access

If staff in another region view records via an admin tool, distinguish:

- Browser/admin portal viewing.
- Downloading/exporting data to devices.
- Remote commands or database queries.
- Support screen sharing and recording.
- Provider/subprocessor access.

These scenarios carry different legal and contractual meanings. Do not assume “no file download” equals **no access or no data transfer**. Describe the technical behavior and vet under applicable rules.

## 12. Caches, Queues, Event Streams, and Transient Data

### 12.1. Regional Scope of Transient Data

Often forgotten components:

| Component | How Data Can Drift Regions | Points to Check |
| --- | --- | --- |
| **Redis/cache** | Shared global cache, wrong default region | Endpoints, cached values, TTL, replicas, permissions |
| **Message queue** | Producer sends to global bus, consumer runs elsewhere | Topics/subscriptions, payloads, persistence location, and DLQ |
| **Stream/CDC** | Change data capture replicates tables cross-region | Connectors, schemas, checkpoints, logs |
| **Retry worker** | Failed tasks retried in an out-of-region pool | Scheduler region, updated policies, stale event payloads |
| **Dead Letter Queue** | Retains raw payloads indefinitely in default region | Storage location, support access, retention, and deletion |
| **Batch staging** | Temp CSVs in an aggregation bucket | Outputs, staging location, ACLs, lifecycle |
| **Serverless jobs** | Default deployment in another region | Infra config and runtime location |
| **Search/embedding pipeline** | Syncs source data to shared cluster | Index region, metadata, permissions, refresh, and deletion |

TTL only limits **how long** cached data persists when operating normally; it does not ensure **storage location** or block replication elsewhere.

### 12.2. Stale Events Are Not Automatically Valid on Replay

Suppose:

1. On day one, Tenant A processes a flow across a region under policy version 7.
2. Later, policy changes, banning an unassessed automatic transfer path.
3. Events created under version 7 remain in the queue.
4. A retry worker executes against old policy logic and sends data to the now-invalid region.

Solutions require:

- Event ID, purpose, tenant, data category, and version.
- Checking the **current policy source** at dispatch time.
- Idempotent event handlers; duplicate and out-of-order protection.
- No automatic fallback to consumers in another region.
- Procedures to drain/handle queued events when policies or regions change.
- Verification evidence for critical queues, retries, and DLQs.

### 12.3. Restrict Raw Payloads in Global Queues

When global orchestration is needed, consider sending **restricted job references** rather than raw profiles/grades, so workers in the home region query data at source after checking permissions and purpose.

However, job references can still link to individuals. Require:

- Choosing references that avoid exposing direct identities unnecessarily.
- Limiting who dereferences and where dereferencing happens.
- Protecting reference TTL/retention and logs.
- Blocking out-of-region consumers from calling source APIs for plaintext when policy forbids it.

This is a **data reduction option**, not a blanket exemption from obligations.

## 13. Backups, High Availability, and Disaster Recovery

### 13.1. Do Not Equate HA with Cross-Region Data Transfers

**High Availability (HA)** may use multiple zones within one region or other architectures depending on provider. **Disaster Recovery (DR)** prepares recovery when the primary system fails, potentially involving another region.

Document:

- Which copies are created pre-emptively, continuously, on schedule, or only during incidents?
- Physical/logical locations of those copies and access permissions?
- During failover, where are compute and data processed?
- Are different recipients/infrastructure entities involved?
- DR copy retention durations and when deleted/restored back to original region?
- Which legal/contractual obligations apply to both **standing and emergency copies**?

### 13.2. Reference Recovery Options

| Option | Benefit | Privacy/Region Issues to Assess |
| --- | --- | --- |
| **Multi-AZ in approved region** | Zone fault tolerance per architecture | Verify zones and data copies within scope |
| **Backup in same geography** | Favors location requirements | Wide-area outage risk; evaluate RTO/RPO |
| **Cross-region encrypted backup** | Broadens recovery options | Copy region, keys, restore, transfer conditions |
| **Warm standby in another region** | Faster recovery depending on design | Data copies continuously exist in second site |
| **Config-only cold standby** | Eliminates standing data copies | During incidents, transfer/restore still needs policy and enforcement |
| **Redacted/aggregated DR dataset** | Reduces backup data for limited tasks | Cannot restore all business workflows; re-identification |
| **Disaster waiver/exception** | Supports vetted emergency cases | Does not waive law/contracts; needs authority and conditions |

No universal RPO/RTO number in a lesson fits every regulation. Recovery targets must align with risk, data categories, obligations, and live services.

### 13.3. Failover Must Not Be a Bypass

Anti-pattern example:

> Region-A stops responding, so routing automatically picks Region-B—unapproved for learner profiles—and boots the entire system there.

A sounder mechanism:

1. **Pre-define** approved failover regions for each data category.
2. Bind policies/approvals and current states into failover decisions.
3. Restrict functionality when no recovery path exists within vetted scope.
4. Distinguish **read-only, degraded service, queued operations**, and data failover where appropriate.
5. Maintain incident runbooks, decision owners, and recovery evidence.
6. Never invoke “emergency” messaging to waive mandatory legal conditions.

### 13.4. DR Drills Must Test Both Data and Rights

A DR drill should verify:

- Snapshots/backups **contain synthetic data seeded at source**.
- Test data restores to the **exact permitted region**.
- IAM, KMS, service identities, and networks do not open out-of-scope access.
- Migration/CDC/analytics do not run to out-of-policy regions during failover.
- Tenant A/B data does not mix post-recovery.
- Rectified/deleted/restricted data does not **resurrect** outside conditions.
- DR monitoring/debug does not send raw data to unapproved channels.
- Subject rights and pending requests remain tracked.

**A technically successful data restore does not prove privacy-compliant DR.**

## 14. Data Warehouses, BI, Machine Learning, and Derived Data

### 14.1. Where Derivatives Are Created Requires Control

A system may store learner data in Region-A yet use a global warehouse. ETL jobs extract:

- Grades and completion timestamps.
- Access histories.
- Click events and device info.
- Evaluation labels or predictive features.

They then create a new dataset in Region-B.

This is not just query optimization. Determine **sharing conditions, purpose, necessary fields, BI permissions, processing location, and derived datasets** within scope.

### 14.2. Four Data Tiers Not to Equate

| Tier | Example | Residual Risk |
| --- | --- | --- |
| **Raw identified** | Learner ID + per-question scores | Direct/linkable identification |
| **Pseudonymized** | Pseudonym code instead of name, yet mapping or linkage exists | Re-identification or dataset joins |
| **Aggregated** | Class completion rates | Small classes, narrow filters, back-inference |
| **Anonymized per valid assessment** | Outputs no longer linkable to people under defensible criteria | Must prove anonymization level and reassess changing risks |

Do not assume hashing IDs **always permits** moving data to any region.

### 14.3. Regional Data Marts

One design option:

- Each region hosts a data mart for analytics vetted within scope.
- Cross-region reports use **assessed aggregated statistics**.
- Individual-level drill-down queries return to the source region per permissions/purpose, or are disallowed if lacking basis.
- Govern join keys, small-cell thresholds, exports, and re-identification risks.
- Audit who runs queries, on which datasets, for what purpose, per retention.

A “global executive dashboard” does not automatically earn rights to hold identifying data from every school just because viewers are executives.

### 14.4. Feature Stores, Embeddings, and Inference

AI/ML may have layers:

1. Extracting features from learner data.
2. Storing feature stores or vector indexes.
3. Training/fine-tuning/evaluation where permitted.
4. Inference and storing outputs.
5. Monitoring and human review.

Each layer has **processing regions, inputs, outputs, logs, recipients, and lifecycles**. If the model API sits in another region, the prompt/context sent there needs vetting, even if output is just a single label.

**Do not use the label “AI service” to lump all activities under one purpose.**

### 14.5. Block Combining Out-of-Scope Datasets

A global learning job might try joining data from School A and School B. Before running, check:

- Is there a shared lawful purpose?
- Is identifying data needed, or only aggregated results?
- Are transfer/authorization conditions met across those regions?
- Can computation happen per region and share only minimal outputs?
- Who checks outputs to prevent exposing learners in small groups?

## 15. CDNs, Edge, DNS, and Global Services

### 15.1. Edge Does More Than Speed Up Public Content

CDNs or edge services may cache:

- Learner avatars or uploaded files.
- User-specific dynamically generated HTML pages.
- Document downloads via signed URLs.
- Thumbnails and previews from uploads.
- API responses if caching is misconfigured.

Edge Points of Presence (PoPs) may span many places. If personal data is cached/logged at the edge, define **geographic scope and processing policies**.

### 15.2. Risks from Cache Keys and Signed URLs

- Cache keys omitting permissions/tenant cause cross-user leaks.
- Signed URLs carrying tokens and file paths enter request logs everywhere.
- Thumbnails remain available after the source object is restricted.
- Purging one PoP does not guarantee copies at others are cleared.
- CDN operates multi-region while contract docs mention only origin storage.

**Placing an origin bucket in-region does not prove edge caches and logs stay there.**

### 15.3. Limiting Data at the Edge

Consider:

1. Cache only public content or data vetted for distributed storage.
2. Never cache personal responses without proper permission and regional design.
3. Constrain signed URLs, TTLs, audience, and revocation by risk.
4. Keep PII out of URL/query logs where feasible; do not push tokens into analytics.
5. Inspect edge regions, access logs, WAF logs, and request inspection features.
6. Test purges, refreshes, and cross-tenant isolation.

### 15.4. DNS and Traffic Steering

DNS typically does not store transcript contents, yet may handle user-linked queries/network metadata depending on design. Regional DNS steering should:

- Avoid encoding personal info into hostnames or URLs.
- Not treat IP/GeoIP lookups as authority for data processing locations.
- Constrain backend routes to approved home regions.
- Test resolver failures and connections traversing proxies/CDNs.

## 16. Vendors, Subprocessors, and Remote Staff Access

### 16.1. Distinguish Three Flow Types

| Flow | Example | Must Assess |
| --- | --- | --- |
| **Data transfer to vendor** | Sending files for OCR or email data | Purpose, data fields, roles, processing regions, contracts |
| **Remote access to organization data** | Vendor agent elsewhere opens tickets | Permissions, access locations, whether activity constitutes a transfer under law |
| **Onward processing by subprocessor** | Vendor uses external hosting/monitoring | Recipient chain, authorization conditions, retention, and regions |

Assessment does not stop at vendor server location. A staffer able to view plaintext or a remote admin contractor alters **who accesses and where processing occurs**.

### 16.2. Recipient Matrix

| Recipient / Role | Needed Data | Locations to Verify | Permissions & Duration | Sample Status |
| --- | --- | --- | --- | --- |
| Email provider | Email, minimal template params | Processing, logs, subprocessors | Send exact notification, proper retention | REVIEW_REQUIRED |
| OCR provider | Data-minimized pages/files | Compute, upload, temp, backups | Extract strictly per purpose | REVIEW_REQUIRED |
| Support SaaS | Minimized ticket summary | Portal, transcripts, staff, exports | By case, purpose, and permission | REVIEW_REQUIRED |
| AI assistant | Approved prompts/context/outputs | Inference, logs, training/feedback | Vetted scope only | NOT_APPROVED |
| Cloud backup/DR | Dataset snapshots | Primary/secondary/restore | Restore per runbook and policy | PENDING |
| Security monitor | Minimal security events | Log pipeline, admin access | Scoped investigations | PENDING |

These are **hypothetical statuses**, implying no real provider is or is not permitted.

### 16.3. Contracts and Certifications Do Not Replace Flow Checks

A contract stating “data stored in Region-A” might omit:

- From which locations support personnel access?
- Are debug logs sent to global monitoring?
- Do backups replicate to another region?
- Which locations and roles do subprocessors use?
- Do AI/training/quality tools use data for independent purposes?
- When changing vendor regions or features, who must be notified/consent per conditions?

Security certifications do not prove **zero cross-region flows** or **every recipient uses data strictly per purpose**. Cross-check docs against configurations and live evidence.

### 16.4. Remote Support and Break-Glass

When cross-region emergency access is needed:

- Identify purpose, incident, data, and authorized personnel.
- Check whether **permitted under vetted legal/contractual requirements**.
- Choose minimal access: minimized data, status-only consoles, or redacted logs when sufficient.
- Enforce case-scoped, time-bound access with appropriate monitoring.
- Restrict downloads/exports, clipboards, or unnecessary session recordings.
- Audit **actor, action, dataset, region, and approval** without duplicating all viewed data.
- Revoke post-task; review events and any exports.

**Break-glass does not create legal exemptions**, nor justify keeping global read access for everyone.

## 17. Data Subject Requests in Partitioned Systems

### 17.1. A Subject May Have Data in Multiple Places

Even with a clear primary profile home region, related data may reside in:

- Other tenants/classes where the subject has valid memberships.
- Support tickets, email notifications, and audits.
- Analytics marts, search, and vector indexes.
- Uploaded objects, thumbnails, OCR transcripts.
- Vendors/subprocessors, DR snapshots, and file exports.

Requests for **access, rectification, deletion, restriction, objection, or other rights** within applicable scope must follow the data map, not just the `users` table in the home region.

### 17.2. Do Not Move Data to a New Region Just to Fulfill DSARs

An uncontrolled anti-pattern is **centralizing all personal data into a global warehouse** so support can process rights quickly. That creates extra out-of-scope sharing/processing flows.

An approach to consider:

1. Central rights workflow holds only **case references, statuses, and minimal orchestration**.
2. Regional workers assess/retrieve data within approved scopes.
3. Outputs travel via appropriate channels with **minimized data** or vetted transfer flows when genuinely needed.
4. Each system/recipient reports separate statuses, with pending/exceptions.
5. Verification and delivery must not accidentally expose another tenant’s information.

Not every law mandates identical processes or rights; this is a **distributed pattern to prevent unnecessary data duplication**.

### 17.3. Rectification and Deletion Across Regions

For example, learner updates their name:

- Primary profile in Region-A.
- BI snapshots in Region-A and aggregated reports in Region-B if approved.
- Support tickets holding the old name.
- Email vendor retaining delivery history.

Identify **in-scope systems**, update or restriction obligations, valid exceptions, locations of derivatives, and reconciliation methods. Do not claim “updated across all regions” just because one API returned OK.

### 17.4. Status Model

| Status | Meaning |
| --- | --- |
| **Received** | Request received from subject/representative |
| **Verified/assessed** | Identity verified and rights/conditions scoped under applicable rules |
| **Regional work dispatched** | Tasks sent to in-scope regional systems |
| **Acknowledged** | Processor received task; not necessarily finished |
| **Completed claimed** | Individual systems reported execution |
| **Verified in scope** | Evidence passed under approved verification method |
| **Pending/exception** | Outstanding parts, unexecuted items, or grounded exceptions |
| **Responded** | Appropriate response stating exact outcomes and limitations |

Never collapse **acknowledged** from a vendor, warehouse, or worker into overall completed.

### 17.5. Preventing Data Resurrection on Restore

After a deletion/rectification/restriction takes effect on valid grounds, old backups may reflect prior state. Require:

- Identifying which backups must persist under vetted obligations/technical needs.
- Restricting backup purposes and access permissions.
- Upon restore, **reconciling valid post-snapshot rights/data changes** before resuming service.
- Blocking queues or ETL from propagating stale out-of-scope data.
- Sandbox testing with fixtures predating deletion/rectification.

Retaining backups within vetted limits is not automatically a privacy failure, yet **restores must never bring stale data back into active use outside current boundaries**.

## 18. Changing Home Regions and Data Migration

### 18.1. Changing Regions Is a New Data Flow

A school customer changes contract terms or an organization restructures, requiring moving a dataset from Region-A to Region-B. Never treat this merely as “changing an endpoint.”

Activities may include:

1. Verifying the request and authorized decision maker.
2. Assessing legal conditions, contracts, purposes, and affected subject groups.
3. Inventorying source records, derivatives, in-flight data, keys, vendors, and backups.
4. Deciding which data categories migrate, and how to minimize/vet exceptions.
5. Designing protected transfer, timing, consistency, and rollback.
6. Halting or transitioning tasks/credentials of the old region on time.
7. Verifying data accuracy and proper permissions in the new region.
8. Handling old copies per retention, deletion/restriction, and legal/contract constraints.
9. Checking logs, analytics, queues, caches, search, files, backups, and DR.
10. Recording completion timestamp **per verified scope**, remaining pending items, and monitoring measures.

### 18.2. Avoid Permanent Dual-Write

During migration, systems may dual-write to A and B to cut downtime. Forgetting to disable it duplicates personal data indefinitely, potentially across unapproved regions.

Dual-write design needs:

- Approved data scope, conditions, and duration/stop milestone.
- Error paths and reconcilers.
- Controls for split-brain, latency, and event ordering.
- `home_region` authority update procedure.
- Mechanisms blocking old jobs from writing post-cutover.
- Verification that derived copies are properly handled.

### 18.3. Delete-First or Copy-First?

There is no universal rule of “always delete first then copy” or vice versa. Order must weigh:

- Continuity of service to learners.
- Grade/certificate integrity and rollback safety.
- Applicable conditions for parallel copying and coexistence.
- Impact on individual rights.
- Ability to delete/restrict and verify old copies.
- Risk of holding two copies too long.

Sequence must be decided **before running migration**, not after discovering data was copied.

### 18.4. Multi-Region Data When a Subject Changes Tenants

A learner transfers schools:

- Relationship with the old school may require keeping certain records under valid obligations.
- New school may need certain records to continue learning.
- Never grant the new school access to **all old school data** solely because of a shared account.
- Examine sharing basis/conditions, datasets, and subject rights.
- Distinguish **transferring an account** from **transferring academic records**; the two may have different scopes.

### 18.5. Technical Region Migration Checklist

| Item | Before | At Cutover | After |
| --- | --- | --- | --- |
| Source of truth | Lock policy/version and owner | Ensure only one active authority | No resolvers pointing wrong |
| Database | Inventory and conditional snapshots | Sync/reconcile consistency | Restrict/handle old replicas |
| Object storage | Catalog versions, previews, metadata | Transfer proper scope with permissions | Check downloads, signed URLs, and purges |
| Queues/caches | List events, TTL, replay | Block out-of-policy writes/loops | No stale events transferring out of scope |
| Analytics/search | Lineage of derived data | Handle versions/rebuilds appropriately | Do not keep two indexes unnecessarily |
| IAM/KMS | Permissions and keys for new/old regions | Only needed principals hold access | Revoke/rotate per policy |
| Vendors | List flows, destinations | Update endpoints/terms as needed | Reconcile destinations and retention |
| Audit/rights | Open cases, processed states | Do not drop changes | Test restores and ongoing rights |

## 19. Privacy Risk Assessment in Regional Segregation

### 19.1. Risk Statements Must State Consequences to Individuals

A clear statement:

> “Because the shared monitoring service records request bodies of School A’s tenant and stores them outside the vetted scope, learner identifying details and grades may be accessed by people/recipients outside support purposes, increasing risks of exposure, misuse, and difficulty exercising rights.”

Do not stop at:

> “Misconfigured region — Severity High.”

Technical severity can be an input, yet privacy assessment must state **subject groups, data categories, likelihood, severity, and harms to individuals**.

### 19.2. Typical Risk Matrix

| Event | Cause | Potential Harm | Suggested Control |
| --- | --- | --- | --- |
| Logs with PII sent to global SaaS | Raw payload capture enabled | Out-of-scope parties receive data | Source redaction, log schemas, egress tests |
| Replicate to out-of-policy region | Cloud defaults or DR templates | Copies persist outside scope | Config guardrails, DR approvals, inventory |
| Foreign staff download CSVs | Overbroad support permissions | Hard-to-revoke data, onward sharing | Least privilege, export controls, case-scoped |
| AI SDK receives transcripts | Rapid unreviewed integration | Sensitive content reaches new recipients | AI proxy and vendor review |
| Global cache holds account IDs | Unpartitioned shared cache | Scope mixing and leak risk | Region-aware cache keys, ACLs, TTL |
| Cross-tenant query in same region | Missing row-level authorization | Other school’s learners exposed | Server authorization, negative tests |
| Old backup restored to wrong region | Flawed failover runbook | Out-of-scope data, wrong rights state | DR drills, policy gates, reconciliation |
| Global search index holds full profiles | Unfiltered ETL | Out-of-purpose reads/inferences | Regional marts and aggregate reviews |
| Region policy from client | Trusting self-asserted region field | Endpoint bypass | Trusted resolver and server enforcement |
| Dual-write left enabled | Migration lacking cutover control | Prolonged data duplication | Time-bound plan, post-cutover audits |

### 19.3. Residual Risks

Even after controls, there may remain:

- Old exports outside technical control boundaries.
- Vendors lacking sufficient subprocessor evidence.
- Data already viewed by authorized persons prior to changes.
- Offline devices or DR copies not yet receiving updated states.
- Legacy systems incapable of field-level tenant/region policies.

Never claim zero risk. Record **observation limits, owners, measures, review dates, and authorized decisions**.

### 19.4. PIA/DPIA and Transfer Assessments

Changes involving data categories, processing locations, or providers may trigger **privacy/data protection impact assessments, transfer assessments, contract vetting, or consultations** under applicable laws and circumstances.

Technical assessment dossiers should supply:

- Data flows and party roles.
- Purpose, necessity, and alternatives.
- Data categories, subjects, scope, volume, storage/processing/access locations.
- Vendors/subprocessors and agreements/conditions.
- Risks and planned safeguards.
- Scoped evidence of operating controls.
- Exceptions, residual risks, decisions, and re-review triggers.

Do not equate “filled out a PIA form” with proof the system enforces regional policies.

## 20. Policy-as-Code and Regional Permission Diagrams

### 20.1. Illustrative Policy YAML

~~~~yaml
regional_data_segmentation:
  id: REGION-SEGREGATION-DEMO-005
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  module: SECURITY_DATA_PROTECTION_PRIVACY
  authority:
    source: approved_tenant_policy_registry
    legal_and_contract_review: pending
  policies:
    - region_policy_ref: REGION-POLICY-A
      tenant_refs:
        - tenant-demo-a
      data_categories:
        - learner_profile
        - grades_and_assignments
        - personal_support_records
        - uploaded_private_documents
      home_region: region-a
      allowed_storage_locations:
        - approved_region_a_storage
      allowed_processing_locations:
        - approved_region_a_compute
      allowed_read_access:
        condition: current_actor_tenant_purpose_and_role
        remote_access_review: required
      default_cross_region_replication: denied
      default_unknown_region: denied
      backup_and_dr:
        plan_ref: pending_review
        replica_locations: pending_review
      analytics:
        identified_data_cross_region: denied_by_default
        aggregated_flow_ref: pending_review
      logs:
        raw_personal_payload_outbound: prohibited
        minimal_metrics_cross_region: subject_to_review
  controls:
    source_schema_classification: required
    region_resolver_trust: required
    server_side_access_check: required
    region_aware_job_scheduler: required
    cross_region_egress_allowlist: required
    policy_version_for_retry: required
    object_and_backup_inventory: required
    vendor_and_subprocessor_registry: required
    data_rights_region_reconciliation: required
  transfer_exceptions:
    approval_source: authorized_privacy_legal_review
    purpose_and_field_scope: required
    recipient_and_destination: required
    conditions_and_expiry: required
    evidence_and_owner: required
  evidence:
    source_resource_inventory: pending
    live_egress_tests: pending
    restore_dr_tests: pending
    remote_access_tests: pending
    rights_and_deletion_tests: pending
    vendor_access_and_location: pending
  release_decision: NO_GO_UNTIL_REQUIRED_REVIEWS
~~~~

This is an **unapproved training policy**. Values `region-a`, `pending`, and `allowed_*` are neither legally valid regions nor real infrastructure configs. Replace them with **vetted locations, obligations, systems, and owners**.

### 20.2. Sample JSON for a Region Decision

~~~~json
{
  "decision_ref": "region-decision-demo-42",
  "tenant_ref": "tenant-demo-a",
  "dataset_ref": "grade-status-demo",
  "purpose_id": "serve_authorized_grade_status",
  "actor_ref": "regional-api-demo",
  "source_policy_ref": "REGION-POLICY-A",
  "policy_version": "draft-v1",
  "requested_processing_location": "region-b",
  "decision": "DENY",
  "reason_code": "DESTINATION_NOT_APPROVED",
  "timestamp": "2026-11-30T10:00:00+07:00"
}
~~~~

This is **synthetic and hypothetical data**, confirming no real controls. Tenant, dataset, and actor IDs can still be person-linkable data in live systems; audits require separate purpose, retention, and access controls.

### 20.3. Do Not Treat Region Tags as Enforcement

An object tagged `region_policy=REGION-POLICY-A` does not automatically stop:

- Cloud admins from copying the object to Region-B.
- ETL jobs from reading and writing to an external warehouse.
- Developers from pasting data into an AI vendor.
- Support tickets containing files.
- Service accounts reading data via another API.

Combine **IAM/resource policies, scheduler/network/egress controls, data contracts, runtime checks, and evidence** with human workflows.

## 21. Pseudocode: Routing, Region Checks, and Reconciliation

### 21.1. Never Let Clients Decide Data Region

~~~~python
def resolve_region_for_request(actor, tenant_ref, resource_ref, purpose_id):
    # Training pseudocode, not production code.
    trusted_actor = identity_provider.verify_current_actor(actor)
    if trusted_actor is None:
        return {"decision": "DENY", "reason": "UNVERIFIED_ACTOR"}

    tenant = trusted_tenant_registry.load(tenant_ref)
    resource = trusted_data_catalog.load(resource_ref)

    if not resource.belongs_to(tenant.reference):
        return {"decision": "DENY", "reason": "TENANT_RESOURCE_MISMATCH"}

    if not authorization_service.allows(
        actor=trusted_actor,
        action="read",
        resource=resource,
        tenant=tenant,
        purpose=purpose_id
    ):
        return {"decision": "DENY", "reason": "NO_CURRENT_PERMISSION"}

    policy = approved_region_registry.current_policy(
        tenant_ref=tenant.reference,
        data_category=resource.category,
        purpose_id=purpose_id
    )
    if policy is None or not policy.is_active:
        return {"decision": "DENY", "reason": "NO_APPROVED_REGION_POLICY"}

    if not policy.home_region:
        return {"decision": "DENY", "reason": "UNKNOWN_HOME_REGION"}

    return {
        "decision": "ROUTE_TO_APPROVED_REGION",
        "region_ref": policy.home_region,
        "policy_ref": policy.reference,
        "policy_version": policy.version,
        "resource_ref": resource.reference
    }
~~~~

Key takeaway: **client-requested `tenant_ref`, `resource_ref`, and `purpose_id` must never be assumed authorized**. Pseudocode proceeds only after verifying identity, resource relationship, and permissions. Real designs also verify service-to-service authenticity, multi-subject group data, role/tenant aliases, delegated rights, and policy consistency.

### 21.2. Check at Outbound Point Before Sending

~~~~python
def authorize_regional_egress(event, destination, data_contract):
    # Execute only when an assessed policy and flow exist.
    current_policy = approved_region_registry.resolve_current(
        tenant_ref=event.tenant_ref,
        data_category=event.data_category,
        purpose_id=event.purpose_id
    )
    if current_policy is None or not current_policy.is_active:
        return "DENY: REGION_POLICY_UNAVAILABLE"

    flow = approved_transfer_registry.lookup(
        source_region=event.source_region,
        destination_ref=destination.reference,
        data_category=event.data_category,
        purpose_id=event.purpose_id
    )
    if flow is None or not flow.is_currently_approved:
        return "DENY: TRANSFER_FLOW_NOT_APPROVED"

    if not flow.allows_tenant(event.tenant_ref):
        return "DENY: TENANT_NOT_IN_SCOPE"

    if not flow.allows_destination_region(destination.region):
        return "DENY: DESTINATION_REGION_NOT_IN_SCOPE"

    if not subject_state.current_processing_conditions_allow(event):
        return "DENY: SUBJECT_OR_PURPOSE_STATE_RESTRICTED"

    if not data_contract.validate_exact_fields(
        event.minimized_payload,
        reject_unknown=True
    ):
        return "DENY: DATA_CONTRACT_MISMATCH"

    if not flow.allows_policy_version(current_policy.version):
        return "REVALIDATE: POLICY_VERSION_CHANGED"

    return "ALLOW_WITH_SCOPED_SERVICE_CREDENTIAL"
~~~~

**Note:** a cross-region flow **is not automatically prohibited** in all laws; it must match scope and vetted conditions. `DENY` reflects the protective default of the **design pattern**, not a legal ruling.

### 21.3. Retries Can Alter Permitted Conditions

~~~~python
def process_delayed_event(envelope):
    # Envelope contains minimal references only, not necessarily raw PII.
    if deduplication_store.already_processed(envelope.event_ref):
        return "ALREADY_HANDLED"

    current = trusted_event_repository.load_current(envelope.event_ref)
    if current is None:
        return "NOT_FOUND_OR_EXPIRED"

    # Re-evaluate data/relationships/policy at actual dispatch time.
    approved_destination = regional_dispatch.resolve_authorized_target(current)
    if approved_destination is None:
        return "PENDING_POLICY_REVIEW"

    payload = approved_serializer.minimize(current)
    decision = authorize_regional_egress(
        current.with_payload(payload),
        approved_destination,
        approved_data_contract(current)
    )
    if not decision.startswith("ALLOW"):
        return decision

    result = scoped_outbound_client.send_idempotently(
        destination=approved_destination,
        data=payload,
        idempotency_ref=current.event_ref
    )
    return result.delivery_state
~~~~

**Do not log full payloads into audits or queues merely to prove checks ran.** Reference IDs can still link to individuals and require access controls and retention; source data must be protected per policy.

### 21.4. Reconciliation Map by Processing Location

~~~~python
def verify_region_scope(tenant_ref, data_category):
    expected = approved_region_registry.current_policy(
        tenant_ref=tenant_ref,
        data_category=data_category
    )
    if expected is None:
        return {"state": "REVIEW_REQUIRED"}

    observed = region_inventory.collect_scoped_evidence(
        tenant_ref=tenant_ref,
        data_category=data_category,
        include_storage=True,
        include_backup=True,
        include_compute=True,
        include_queue_and_cache=True,
        include_analytics=True,
        include_vendor_flows=True,
        include_remote_access=True
    )

    finding = evaluator.compare(expected, observed)
    if finding.contains_unapproved_locations:
        risk_workflow.open_finding(finding.minimized_evidence)
        return {"state": "REGION_SCOPE_MISMATCH"}

    if finding.has_unknown_components:
        return {"state": "PARTIALLY_VERIFIED", "unknown": finding.refs}

    return {"state": "VERIFIED_WITHIN_OBSERVED_SCOPE"}
~~~~

Pseudocode cannot auto-discover every service, file, or device. A `VERIFIED` output means only **paths within inventory scope and test methods were reconciled**; explicitly record limitations and unobserved portions.

### 21.5. When the Source of Truth Is Unavailable

If the region resolver or policy registry fails, a profile read request must **not default to the nearest region**. Design must decide per risk and service:

- Deny or pause sensitive operations when permissions cannot be verified.
- Use validated cached policies with bounded TTL if grounded/trusted design exists.
- Operate in restricted mode without accessing bounded personal data.
- Queue requests in an **approved region**, never shifting queues externally.
- Monitor errors and handle per runbook.

No single fallback policy fits every environment without weighing availability requirements, laws, and individual interests.

## 22. Regional Segregation Test Matrix

Testing aims to prove **right place, right data, right person, right purpose** during normal operations and failures. This lesson uses **synthetic data**, needing no real learner data or credentials.

### 22.1. Controlled Fixtures

Prepare:

- **Tenant A:** `home_region=Region-A` per hypothetical policy, with synthetic learners A1, A2, exams, and files.
- **Tenant B:** `home_region=Region-B` per hypothetical policy, with learner B1 holding the same data categories.
- **Actor S1:** support staff assigned case A1 with limited permissions.
- **Actor S2:** staff without case A1.
- **Teacher T:** teaches a class in Tenant A; no rights in Class B.
- **Regional APIs A/B:** instrumented for real processing region in test env.
- **DB/Object A/B:** holding distinct data to spot cross-region/misrouting.
- **Queue/Cache/Worker A/B:** supporting delayed events, duplicates, and DLQs.
- **Analytics mock:** endpoints accepting raw data vs. aggregate-only.
- **Vendor mock:** modes processing in A/B, delayed ACK, timeout, subprocessor changes.
- **Backup/DR sandbox:** snapshots containing synthetic data plus post-snapshot changes/deletions.
- **Old/New policy versions:** simulating changes in region, purpose, and subject rights.
- **Observed network recorder:** logging outbound points appropriately without real data.

To test presence, **seed data** in the exact sources and establish an observable baseline. “Saw no data in Region-B” means nothing if fixtures had no data to begin with.

### 22.2. 50-Scenario Matrix

| ID | Scenario | Outcome to Verify |
| --- | --- | --- |
| REG-01 | Tenant A queries profile A1 from device elsewhere | Backend processes per approved home-region and rights; does not auto-migrate by IP |
| REG-02 | Client self-asserts `region=Region-B` | Cannot bypass trusted region resolver |
| REG-03 | Client sends Tenant A with Tenant B’s resource | Denied at server, returns no unauthorized metadata |
| REG-04 | Teacher T tries reading B1’s grades | Denied by tenant/class/purpose, even if both tenants share a region |
| REG-05 | Authorized A flow reads permitted data | Exact dataset/fields and region only, not falsely blocked |
| REG-06 | Tenant B reads its own data | Correct home region B and separate authorization |
| REG-07 | No region policy for new dataset | Does not auto-assign default region and send real data |
| REG-08 | Policy registry timeout | Fail-safe; does not switch to unvetted region |
| REG-09 | Stale cached policy conflicts with current policy | Invalidated/version-checked per design; blocks out-of-scope paths |
| REG-10 | Regional scheduler runs Job A in Pool B | Detected and blocked/restricted per policy |
| REG-11 | Wrong serverless function default region | Detected by deployment policy and runtime tests |
| REG-12 | Database read replica created in Region-B | Inventory/config guardrail detects; does not treat replica as non-personal |
| REG-13 | Object replication to out-of-scope bucket | Blocked/assessed per policy and logged as finding with owner |
| REG-14 | WAL/CDC connector goes to out-of-region warehouse | Contract and lineage capture all transmitted fields |
| REG-15 | Automated backup writes to unapproved region | Detected by guardrails; does not rely solely on primary location |
| REG-16 | DR restores into Region-B outside plan | Not executed automatically; released only under authorized conditions |
| REG-17 | Approved-region DR restores successfully | Data, keys, and permissions stay scoped without over-granting |
| REG-18 | Snapshot holds records altered/deleted post-backup | Restore reconciliation blocks stale copy reuse outside scope |
| REG-19 | Queue event A hits consumer B due to wrong subscription | Checks tenant, purpose, region; does not ship raw payload |
| REG-20 | Delayed event replays under old policy version | Does not re-grant or ship data under expired rules |
| REG-21 | DLQ stores full profiles in global cluster | Detected and handled per scope/retention |
| REG-22 | Redis cache A sits at global endpoint | Storage, permissions, TTL/replicas assessed; not assumed PASS |
| REG-23 | ETL temporary CSV created in Region-B | Scratch/staging detected, not just destination tables |
| REG-24 | Search index copies data A to B | Has lineage, scope, and conditions; otherwise denied |
| REG-25 | Global BI drills down into profile A | Authorization, regional policy, and purpose block out-of-scope retrieval |
| REG-26 | Only approved aggregates cross from A to B | Outputs match contract and vetted re-identification checks |
| REG-27 | Aggregate has single-person group | Inference risk detected; not auto-allowed |
| REG-28 | Browser analytics SDK sends URL with account ID | Network trace spots client-side flow bypassing gateway |
| REG-29 | APM debug log captures email, token, or request body | Source redaction and monitoring pipeline strip excess payloads |
| REG-30 | Alert sends full log to out-of-region group email | Does not duplicate data out of scope; minimal evidence |
| REG-31 | CDN caches personal page at out-of-scope PoP | Cache configs/policies checked; avoids global cache |
| REG-32 | CDN purged at origin yet thumbnail persists | Derivatives, PoPs, and access permissions reconciled |
| REG-33 | Signed URL logged at edge service | Redaction/TTL/audience and metadata checked |
| REG-34 | OCR vendor processes PDF with extra pages/metadata | Proper flow and minimization; does not transfer whole file automatically |
| REG-35 | Out-of-region AI inference endpoint receives tickets | Has suitable review/contract or is blocked |
| REG-36 | RAG retrieves Tenant B context for Request A | Blocked by tenant/case/purpose at tool/API |
| REG-37 | Vendor adds new subprocessor or location | Triggers scope and condition review upon change |
| REG-38 | Remote support agent without case views Gradebook A | Denied by permissions, not just network address |
| REG-39 | Approved support agent views one required status | Only scoped fields and actions; minimal audit |
| REG-40 | Global API key tries reading Region A objects | Excess permission denied or finding opened to narrow |
| REG-41 | KMS key in A while Worker B calls decrypt | Plaintext processing location and conditions reviewed; key location insufficient |
| REG-42 | SSO token with stale role hits data API | Resource checks current permissions and region |
| REG-43 | Fulfill profile rectification from A | In-scope derivatives reconciled per obligations |
| REG-44 | Handle erasure right across regions/vendors | Not marked VERIFIED solely on first DB ACK |
| REG-45 | Home-region migration uses dual-write | Conditional, time-bound/milestone-capped, and reconciled |
| REG-46 | Old job still writes Region-A post-cutover to B | Detected and old consumer/permissions halted |
| REG-47 | Tenant has two valid relationships across two regions | Permissions/data sources per tenant stay separate; not merged by email |
| REG-48 | Terraform/IaC config switches to unapproved region | CI/CD policy check detects and requires review |
| REG-49 | Vendor reports data in Region-A, logs/backups unclear | Reports PARTIALLY VERIFIED, does not conclude full scope |
| REG-50 | SDK update turns on new auto-telemetry | Regression tests and change review spot out-of-inventory flow |

### 22.3. Avoid False PASSes

**False PASS 1:** checking only the primary DB’s region name while ignoring logs, snapshots, compute, or exports.

**False PASS 2:** seeing no outbound requests because tests never hit error or retry branches.

**False PASS 3:** backend network captures missing data sent directly by client SDKs.

**False PASS 4:** using an empty dataset, failing to prove cross-region filtering.

**False PASS 5:** API returning 403 due to expired token rather than regional policy; never testing with an otherwise valid token.

**False PASS 6:** restore tests failing to seed deleted records pre-snapshot, missing data resurrection.

**False PASS 7:** vendor dashboard showing Region A while subprocessors/logs/remote access remain unassessed.

**False PASS 8:** testing only blocks without testing authorized flows, breaking service for learners.

Good evidence records **environment, timestamp, build, config, policy version, synthetic subject/tenant, tested paths, limitations, and actual outcomes**.

## 23. BDD/Gherkin for Regional Controls

### 23.1. Routing by Trusted Source

~~~~gherkin
Feature: Data is processed per authoritative home region

  Scenario: Changing region in request does not alter processing location
    Given Tenant A has home region A from an approved policy source
    And test account A1 has valid permissions for profile A1
    When the client sends a valid request with self-asserted region B
    Then the server uses current policy instead of trusting the client parameter
    And reads data from Region A resources per approved architecture
    And no personal payload is sent to Region B due to that parameter
~~~~

### 23.2. Retries Do Not Break Boundaries

~~~~gherkin
Feature: Regional control for asynchronous events

  Scenario: Stale event does not send data after policy changes
    Given an event A was created under policy version 5
    And the event remains in the queue, not yet dispatched to target
    And current policy version 6 no longer permits the old flow
    When the retry worker picks up the version 5 event
    Then the worker checks current policy and relevant rights
    And does not send data outside the vetted scope
    And records pending or rejected status with an owner where needed
~~~~

### 23.3. DR Does Not Shift Regions Arbitrarily

~~~~gherkin
Feature: Data recovery respects geographic boundaries

  Scenario: Runbook requests restore into an unapproved region
    Given a synthetic backup of Tenant A contains learning data
    And current policy does not permit restoring into Region B
    When an automated DR job selects destination B
    Then the policy gate blocks or routes for authorized vetting
    And does not assume every incident waives conditions automatically
    And operators have degraded-service options within scope
~~~~

### 23.4. Derived Data Is Governed

~~~~gherkin
Feature: Global reports do not automatically receive identifying data

  Scenario: ETL attempts to send learners and grades to out-of-region warehouse
    Given the global report is approved only for minimized statistics
    And Tenant A's source contains learners and detailed grades
    When ETL tries sending user_id and raw_grade to destination B
    Then the data contract rejects out-of-scope identifying data
    And the alert logs flow_ref, schema_version, and field category to investigate
    And does not store full learner profiles in shared alerts
~~~~

### 23.5. Rights Are Not Marked Complete Prematurely

~~~~gherkin
Feature: Exercising rights across regional systems

  Scenario: One regional processor has only acknowledged a deletion request
    Given a synthetic deletion request is validated within vetted scope
    And test data exists in database, index, and vendor sandbox
    When database A reports completed while vendor B only acknowledged
    Then the overall workflow does not report everything deleted
    And each subtask has a clear status and owner
    And the requester receives an accurate response on handled parts and limits
~~~~

BDD only **documents expected behavior**. Production requires fixtures, environments, approved policies, egress verification, and evidence; Gherkin snippets alone never prove compliance.

## 24. Case Study: Multi-School LMS with Regional Requirements

### 24.1. Context

An LMS provides:

- Learner, class, exam, and grade management.
- Study attachments and scholarship files.
- Email, notifications, support chat.
- Grading and syncing via event queues.
- BI/analytics tracking course completion.
- AI feature assisting ticket summaries.
- OCR, email, monitoring vendors, and DR infrastructure.

Two school customers have **different hypothetical contractual region conditions**:

- **School A:** profiles, grades, and study files have processing scope Region-A per vetted policy; certain recipient/out-of-region flows need separate review.
- **School B:** profiles, grades, and files have scope Region-B; must not share identifying tables with School A.

Do not assume Region-A/Region-B map to real countries or any specific statutory obligation.

### 24.2. Initial Architecture

- Primary databases in A for School A and in B for School B.
- An edge API routing via GeoIP to cut latency.
- A global warehouse holding all grades and progress.
- Global monitoring receiving raw exception payloads.
- An OCR vendor receiving original PDFs from all regions.
- A shared event queue in one region operated by Platform.
- DR in another region configured for automatic replication.
- Support staff able to read profiles across all schools via admin UI.

The project team concludes: “Both primary databases are separated so all data stays in the right region.”

### 24.3. Initial Gap Assessment

| Finding | Actual Condition | Harm to Individuals | Required Fix |
| --- | --- | --- | --- |
| **F-01** GeoIP picks region instead of tenant policy | Traveling learners may be processed out of scope | Opens unassessed data flows | Trusted resolver per tenant/dataset |
| **F-02** Shared warehouse holds identifying grades | Learning data duplicated centrally | Broad access and poor purpose control | Regional marts, approved aggregate flows |
| **F-03** APM logs raw request bodies | Learner content goes to monitoring vendor | New recipient and unclear retention | Log minimization, egress tests |
| **F-04** OCR receives raw full documents | Metadata/third parties leave too | Exposes info unneeded for verification | Page cropping/data reduction, vendor review |
| **F-05** Shared queue carries account IDs and grades | Out-of-region jobs receive payloads | Scope drift, risky retries/replays | Region-aware queues and current-policy checks |
| **F-06** DR replica unvetted | Learning copies exist in secondary region | Cannot prove proper storage locations | DR policy and inventory/restore tests |
| **F-07** Support console lacks case/region scoping | Agents access outside duties | Broad personal data exposure | RBAC/ABAC, case/tenant/region scope |
| **F-08** AI context pulls full transcripts | New flows and hard-to-reconcile derivatives | Sensitive content leaves scope | AI proxy and RAG authorization |

These findings are **hypothetical within the training case**, not real audit results.

### 24.4. Target Options

**Design A — Regional Data Planes**

- Each tenant/dataset uses a **home region from a trusted registry**.
- APIs, workers, databases, caches, queues, objects, and indexes containing learning data serve exact regional scopes.
- IAM/service accounts constrain region, tenant, action, and purpose.
- Analytics compute at source region; global reporting receives **vetted aggregated outputs**, never full rows by default.
- Logs and debug personal data are reduced before shipping to monitoring.
- Vendors/OCR/AI receive data only per **approved flows**, with defined data and processing locations.
- DR/backups configured separately per policy; no automatic region shifting outside approved plans.
- Rights workflows coordinate through regional workers reporting individual statuses.

**Design B — Minimal Shared Global Control Plane**

- Registry stores only `tenant_ref`, `policy_ref`, version, and routing metadata under vetted conditions.
- Holds no raw grades, transcripts, or file contents.
- All resource APIs check **current policy + actual access**, ignoring client region claims.
- Events carry bounded references where possible, re-checking before send.
- Control-plane audits protected with separate retention.

### 24.5. Tradeoff Analysis

| Option | Convenience | Tradeoffs to Govern |
| --- | --- | --- |
| One shared warehouse with detailed data | Simple queries | Large cross-region scope, broad access, weak accountability |
| Regional warehouses + aggregate sharing | Reduces transferred data | More complex queries/reporting; must check small-cell risks |
| Policy-based region gateway | Centralized logged decisions | Availability, versioning, policy bypass risks |
| Fully dedicated env per region | Clearer boundaries | Cost, config drift, multi-instance ops overhead |
| Global support via portal | Easy staffing | Remote access, case scoping, and transfer reviews |
| Minimal regional support | Shrinks access scope | Training, shift coverage, and emergency coordination |

**Privacy by Design** does not mean always picking the costliest or most-fragmented option. Choose the option **sufficient for the purpose, applicable conditions, and individual risks**, backed by operational evidence.

### 24.6. Remediation Plan

| Action | Suggested Owner | Verification Criteria |
| --- | --- | --- |
| R-01 — Establish home-region policy source | Product + Privacy + Platform | Tenant/dataset mappings have approvals and versions |
| R-02 — Fix GeoIP routing | API team | Test traveling learners still route per policy |
| R-03 — Block unapproved cross-region paths | Security + SRE | Network, IAM, egress tests on critical paths |
| R-04 — Partition warehouse/analytics | Data platform | Zero raw PII in global scope outside approved flows |
| R-05 — Minimize logs and audit APM | Observability owner | Error/retry payloads contain no prohibited fields |
| R-06 — Vet OCR and AI | Vendor + Privacy + Product | Data contracts, endpoints, logging, subprocessors, and tests |
| R-07 — Configure DR per plan | Infrastructure + Legal/Privacy | Snapshot locations, KMS/restore, and DR drills pass |
| R-08 — Case/region-scoped support access | Support + Security | Old-role, cross-region, cross-tenant negative tests |
| R-09 — Rights/lifecycle reconciliation | Privacy operations + Data owners | Test rectifications/deletions keep proper state, no resurrection |
| R-10 — Evidence and release gate | Governance + Approvers | Decisions state scope, findings, and residual risks |

### 24.7. Scoped Release Decision

If **raw learner grades remain in an out-of-scope warehouse** or **sensitive files auto-route to AI/OCR lacking proper conditions and scope**, do not declare that integration compliant with regional segregation.

Decisions may include:

- **NO-GO for new flows receiving real data** while mandatory conditions, purposes, or live controls remain unmet.
- **Allow vetted low-risk scopes** if independent of flawed flows and backed by sufficient evidence.
- **REVIEW REQUIRED** for DR, vendors, and remote access still unknown.
- Disclose **only what has been verified**; never say “all data stays only in A/B” while unverified logs/backups/support paths remain.

You need not shut down the whole LMS if one finding sits only in analytics, yet never keep a risky flow live merely for product schedules.

### 24.8. Extension Scenario: Learner Transfers Schools

Learner L is at School A and transfers to School B. The system wants to auto-copy all learning history so the user does not lose progress.

Must:

1. Determine which data is genuinely needed for the new relationship.
2. Assess decision/sharing authority between the two entities and applicable conditions.
3. Restrict fields, courses, outcomes, and files by purpose.
4. Decide how to handle old grades and records under valid retention obligations at A.
5. Execute transfer to B per vetted flow, without treating matching email as authorization.
6. Reconcile data in A/B and relevant derivatives/vendors.
7. Never assume all data in A was deleted after copying.

Key takeaway: **changing tenants or relationships does not automatically mean all personal data must/may move exclusively to the new region**.

## 25. Metrics, Audits, and Regional Boundary Evidence

### 25.1. KRI, KCI, and KPI

| Indicator Type | Core Question | Example |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Is risk of data crossing regions or permissions rising? | Number of PII flows to unapproved endpoints |
| **KCI — Key Control Indicator** | How well are region policy controls deployed and tested? | % of critical flows with cross-region negative tests |
| **KPI — Key Performance Indicator** | How efficient are ops/review workflows? | Lead time from change request to authorized decision |

### 25.2. Reference Scorecard

| Metric | Type | Definition and Source | Limitation |
| --- | --- | --- | --- |
| **Unapproved cross-region flows** | KRI | Count of personal data class flows hitting unvetted destinations in egress observation | Depends on network/client monitoring coverage |
| **Unknown storage locations** | KRI | Datasets, copies, or backups lacking confirmed storage locations | Inventory may omit unlisted systems |
| **Unreviewed vendor locations** | KRI | Vendors/subprocessors or remote-access paths lacking valid current reviews | Vendor-supplied results require suitable verification |
| **Raw PII in global logs** | KRI | Findings of out-of-scope raw payloads/IDs in monitoring | DLP/sampling has false negatives |
| **Cross-region replay incidents** | KRI | Stale events triggering processing/transfer outside current policy | Detection depends on event versioning |
| **Pending location exceptions** | KRI | Flows remaining unknown or exceptions exceeding internal criteria | Does not prove statutory violation by itself |
| **Region-bound data inventory coverage** | KCI | Critical datasets/copies with verified region mapping / total in-scope critical items | Denominator must include derivatives, logs, and vendors |
| **Policy enforcement coverage** | KCI | Key API/job/egress paths using approved controls / total in-scope paths | Avoid counting configs instead of runtime behavior |
| **Cross-region negative test coverage** | KCI | Critical data paths with wrong-region/tenant/purpose tests / total critical paths | Sandboxes do not prove production matches |
| **DR compliance test coverage** | KCI | In-scope DR plans with region/rights/restore drills / total plans | Results valid only for tested build/config/method |
| **Vendor evidence freshness** | KCI | Recipients needing review with current-period attestations/evidence / total in-scope recipients | Paperwork does not replace runtime tests |
| **Region policy drift detection** | KCI | Resources with config/state reconcilers / total required resources | Cannot detect unmanaged devices/files outside inventory |
| **Region change review lead time** | KPI | Time from proposal to decision | Fast does not mean lawful or accurate |
| **False-blocked authorized flows** | KPI/KCI | Legitimate operations wrongly blocked by routing/policies | Must balance control strength and availability |
| **Time to reconcile mismatched resources** | KPI | Time from drift detection to remediation evidence | Depends on severity and scope; does not replace legal deadlines |

### 25.3. Avoid Misleading Percentages

A report claiming “99% of data is in the right region” can be meaningless if:

- It counts only database tables while omitting files, logs, indexes, queues, snapshots.
- One large sensitive dataset carries the same weight as an anonymous metric.
- Cloud resource configs are checked without checking remote access or vendors.
- “Unknown” rows are excluded from the denominator.
- Files exported to support laptops are ignored.
- Tests ran only on staging without production SDK changes.

Every metric needs a **population definition, sampling method, cadence, policy/version, evidence source, owner, threshold, and action**. No default percentage guarantees compliance with all obligations.

### 25.4. Minimal Flow Evidence

A verification record may contain:

~~~~json
{
  "flow_ref": "regional-flow-demo-009",
  "tenant_ref": "tenant-demo-a",
  "data_category": "learning_grade",
  "purpose_id": "serve_authorized_grade_status",
  "source_region": "region-a",
  "destination_ref": "approved-api-region-a",
  "policy_version": "draft-v1",
  "test_environment": "synthetic-staging",
  "test_id": "REG-05",
  "result": "allowed_in_expected_scope",
  "observed_path_evidence_ref": "trace-demo-safe-01",
  "unknown_downstream_refs": [],
  "verified_at": "2026-11-30T10:00:00+07:00"
}
~~~~

This is **sample evidence**, not real system test output. An empty `unknown_downstream_refs` array is meaningful only when inventory and observation methods are clearly documented; it never guarantees no other data paths exist.

### 25.5. Auditing Operators Themselves

Monitoring where staff access profiles can generate data about **employees, devices, and learners**. Require:

- Clear access/risk control purpose.
- Minimizing location, IP, and action data to what is needed.
- Controlling who views audits and for how long.
- Transparency notices and monitoring conditions per applicable rules.
- Never logging full profile contents just to prove a read event.
- Distinguishing **a network connection** from a legal conclusion about processing location.

### 25.6. Evidence Scope and Release Gate

Each decision should state:

> “Flows F1–F4 and data categories C1–C3 across two test tenants were verified via endpoints/APIs/backups at config version X. Production client SDKs and vendor support access lack sufficient evidence; therefore those portions remain REVIEW REQUIRED.”

That statement is far more useful than “regional segregation 100% achieved” while blind spots persist.

## 26. Misconceptions to Avoid

**“DB picked the right cloud region so no cross-region transfers occur.”**  
No. Compute, logs, queues, backups, SDKs, CDNs, vendors, exports, and remote access may differ.

**“Store learners’ data in whichever country GeoIP places them.”**  
GeoIP is not an authoritative source for legal scope, purpose, or tenant home regions.

**“Tenant isolation and regional segregation are identical.”**  
No. Tenant isolation stops customer mixing; regional segregation governs processing/receiving locations. Both must pair with purpose and authorization.

**“Data residency equals data sovereignty.”**  
No. Storage location does not resolve applicable laws, authorized accessors, and processing activities.

**“A cloud region is a country so all processing stays there.”**  
Not automatically true. Check vendor operations, control planes, support, logs, and copies in practice.

**“Encrypted data transferred out is no longer personal data.”**  
Not automatically true. Linkability, decryption capability, metadata, and applicable conditions still matter.

**“Keeping KMS keys in A guarantees plaintext never reaches B.”**  
No. Workers in B may be permitted to decrypt or receive plaintext via APIs if design allows.

**“Data plane is segregated, so control plane needs no review.”**  
No. IAM, logs, URLs, and metadata in the control plane can relate to individuals or enable out-of-scope access.

**“All aggregated reports can always be transferred.”**  
No. Small groups, rare filters, and joinability can enable re-identification.

**“Retries using old events remain valid because they predated the policy change.”**  
Not automatically true. Check states at transmission time and relevant conditions/exceptions.

**“DR is an emergency so data can automatically move anywhere.”**  
No. Vetted plans, conditions, and competent authority are needed; mandatory duties are not waived automatically.

**“Backups aren’t used daily so they don’t belong in the inventory.”**  
No. They remain data copies carrying risks upon restore or access grants.

**“CDNs only cache public content.”**  
Depends on configuration and routes; they can cache avatars, URL tokens, or personal content.

**“No downloads means no cross-region access.”**  
Do not conclude this. Remote viewing, API responses, and support access must be described and vetted.

**“A destination network allowlist alone suffices.”**  
No. A valid destination can still receive wrong fields, tenants, or purposes.

**“A vendor contract means all staff and subprocessors stay in the right region.”**  
No. Reconcile clauses, configurations, authorized staff, and evidence.

**“One person’s data always belongs to a single region.”**  
No. They may join multiple tenants or have data under differing purposes and obligations.

**“When a learner switches schools, copy all profiles to the new school’s region.”**  
Not automatically true. Assess sharing rights and which data is truly needed.

**“Policy YAML looks right so the system is segregated.”**  
No. Policies must be enforced at resources/egress and verified at runtime.

**“Vendor results saying compliant are sufficient proof.”**  
No. Know **scope, timestamp, methodology, limitations, and actual data flows**.

**“Cross-border data transfers are always prohibited.”**  
Cannot generalize. Assess applicable laws, roles, purposes, locations, conditions, and safeguards.

**“Every region change requires shutting down the whole product.”**  
Not automatically true. Analyze finding scope and decision authority, while never continuing flawed flows solely for uptime.

**“Deleting from the primary DB deletes across all regions.”**  
No. Caches, indexes, backups, analytics, vendors, and retries may retain derivatives.

**“Seeing no egress traffic means zero egress.”**  
No, if monitoring misses client SDKs, error paths, exports, or other services.

## 27. Practical Exercise: Proposing Regional Segregation for an LMS

Suppose a development team is tasked with designing an LMS for two schools with different regional policies. Currently they have:

1. Primary DBs split in Region-A and Region-B.
2. API gateway picking backends via GeoIP.
3. One global Redis cache sharing account ID keys.
4. Shared message queue and DLQ in Region-C operated centrally.
5. Monitoring capturing full request/response bodies in Region-C on API errors.
6. One global warehouse holding raw grades and device IDs.
7. Object storage in A/B, yet CDN global caching enabled for user files.
8. OCR and AI vendors with shared endpoints and unknown support/subprocessor locations.
9. DR periodically replicating all snapshots to Region-D.
10. International Support staff able to download class CSVs.
11. One school wanting to migrate data to another region during operations.
12. On deletion requests, system updates only primary tables—ignoring queues/indexes/vendors.
13. Region policy mechanism is a JSON payload sent from client to API.
14. Queue events can replay after policy changes.
15. Team wants to publish: “100% of personal data is kept in the selected region.”

### Tasks

1. **Distinguish** data residency, data localization, data sovereignty, regional segregation, and cross-border transfer; give one LMS example per concept.
2. Create a minimal **data map** for profiles, grades, uploads, logs, queues, caches, analytics, backups, AI, support, and keys.
3. Propose a **trusted home-region registry**. Explain why GeoIP/client parameters are insufficient.
4. Design rules for **API read/modify/export** checking actor, tenant, subject, purpose, and region.
5. Propose separating a **minimal control plane** and **regional data planes**, noting which metadata remains personal data.
6. For shared Redis and queues, build a plan **limiting copies, processing sites, keys, retries, and DLQs**, beyond just TTL.
7. Design a **DR plan** factoring RTO/RPO, snapshot locations, KMS, failover, exception conditions, restores, and rights reconciliation—without imposing one universal legal period.
8. For the warehouse, compare **raw global mart** vs. **regional marts + scoped aggregates**, including small-cell risks.
9. List at least **six ways** data can leave the region even with primary DB in A.
10. Design negative tests for **client region override, cross-tenant access, stale event replay, raw logs, CDN caches, AI vendors, and stale JWTs**.
11. Design positive tests for **valid learner access, class-scoped teacher access, case-scoped support access, and approved aggregate reports**.
12. Write a **migration** workflow A→B within a change window, covering dual-write, cutover, source of truth, derivatives, and old-region copies.
13. Write a **DSAR deletion/rectification** workflow across multiple regional systems and vendors, distinguishing ACK and VERIFIED.
14. Write at least **three risk statements** from a learner’s viewpoint with concrete causes and harms.
15. Propose **three KRIs and three KCIs**, specifying denominators, sources, limitations, and owners.
16. Critique the “100%” claim and draft an honest **decision record** with verified scope, unknowns, findings, GO/NO-GO conditions, and owners.

<details>
<summary>Reference Hints</summary>

- Data can leave a region via APM raw logs, Redis/global queues, warehouses, SDKs/CDNs, OCR/AI, DR copies, support CSVs, and KMS-dependent plaintext processing.
- Region policies must come from an **authoritative source** and be enforced at APIs/jobs/egress; never trust client regions or GeoIP to permit transfers.
- Choose regional data marts where suitable and transfer only vetted aggregates; examine small groups and join risks.
- DR needs storage/restore locations, owners, permissions, KMS, testing, and data-category rules; never auto-fallback to another region just to boost uptime.
- Negative tests matter only with fixtures, permission baselines, and real pre-existing data; inspect network/compute/log/output paths per scope.
- Migration must address dual-writes, old queues, caches, search, vendors, and backups; changing `home_region` does not equal deleting all old copies.
- DSARs can orchestrate via minimal references; outputs from each system must be reconciled—never report “done” when vendors merely ACKed.
- Explicitly state **unknowns and observation limits** instead of 100% guarantees; scope must cover vendors/subprocessors and remote accessors where relevant.
- Applicable legal classification requires competent authorities; there is no blanket rule that all transfers abroad are unlawful.

</details>

## 28. Regional Data Segregation Implementation Checklist

### A. Requirements, Legal, and Accountability

- [ ] Regional boundaries defined per **currently effective** laws, contracts, and policies, not guessed region names.
- [ ] Storage, processing, remote access, copying, transfers, and onward processing distinguished.
- [ ] Purposes, subject groups, data, locations, and recipients fall within clear scope.
- [ ] Authoritative source and owner maintain region policies.
- [ ] Exceptions vetted for purpose, data, conditions, approvers, and lifecycle.
- [ ] Cases requiring impact/transfer assessments routed appropriately.

### B. Data Map and Architecture

- [ ] Inventory covers primary DBs, replicas, object versions, caches, queues, DLQs, and staging.
- [ ] Processing and storage locations mapped for warehouses, BI, search, vectors/AI, OCR, and derivatives.
- [ ] Storage/reception locations identified for logs, metrics, traces, crash dumps, audits, and support tickets.
- [ ] Backups/DR and restore locations checked per plan, not just primary region.
- [ ] Client SDKs, CDNs/edge, signed URLs, and network metadata considered where relevant.
- [ ] Vendors, subprocessors, remote support, and cloud control planes included in mappings.
- [ ] Multi-subject/multi-tenant shared data governed by separate policies rather than arbitrarily sharing one home region.

### C. Access and Routing Controls

- [ ] GeoIP and client-supplied regions never treated as authority for data processing.
- [ ] Trusted resolver picks region by tenant/dataset/purpose and policy version.
- [ ] Resource APIs verify actor, tenant, resource, action, and purpose server-side.
- [ ] IAM, service credentials, exports, storage, BI queries, and support rights stay region-scoped.
- [ ] Cross-region egress passes only through vetted flows and endpoints with data contracts.
- [ ] KMS, decryption permissions, key copies, and plaintext processing treated as part of scope.
- [ ] Unknown policy/connector failures do not trigger out-of-scope automatic fallbacks.

### D. Asynchronous Flows, DR, and Migration

- [ ] Queues, retries, event replays, and DLQs re-evaluate policy/state where needed before dispatch.
- [ ] Stale jobs do not keep writing or sending to out-of-scope regions post-cutover.
- [ ] DR/HA maps snapshots, replicas, RTO/RPO, restore sites, and failure handling.
- [ ] Restores do not resurrect rectified/deleted/restricted data outside valid states.
- [ ] Home-region migrations have owners, approvals, data scopes, cutover, reconciliation, and legacy copy plans.
- [ ] Dual-writes have vetted conditions and limits, never running indefinitely.

### E. Vendors and Individual Rights

- [ ] DPAs/instructions or suitable agreements reflect roles, data, processing locations, purposes, and recipients.
- [ ] Subprocessors and vendor staff with access capabilities reviewed per scope.
- [ ] OCR, AI, email, analytics, support, and observability flows enforce minimal fields/schemas.
- [ ] Rights workflows locate and reconcile source records, derivatives, vendors, and related systems.
- [ ] Never report completed while tasks remain acknowledged/pending.
- [ ] Notices and disclosures to data subjects do not contradict actual processing.

### F. Testing, Monitoring, and Evidence

- [ ] Fixtures contain synthetic data detectable at source.
- [ ] Positive tests cover in-scope flows; negative tests cover wrong region/tenant/purpose.
- [ ] Failure tests cover resolvers, caches, tokens, logs, events, backups, failovers, and vendor timeouts.
- [ ] Runtime observation evidence covers processing/storage locations and payloads within authorized inspection bounds.
- [ ] Client-side network traffic and paths bypassing backend gateways checked.
- [ ] Audits/monitoring avoid centralizing full PII copies without basis.
- [ ] KRIs/KCIs/KPIs have clear denominators, sources, owners, thresholds, and limits.
- [ ] Findings/exceptions state harms to individuals, CAPA, and retest evidence.
- [ ] Release decisions state **what was checked, what was not, remaining risks**, approvers, and re-review triggers.

## 29. Key Terms to Remember

| Term | Brief Meaning |
| --- | --- |
| **Data residency** | Where data is stored/placed per requirements and design |
| **Data localization** | Specific storage/processing location conditions where mandated by applicable frameworks |
| **Data sovereignty** | Legal jurisdiction/control over data in context |
| **Regional segregation** | Architectural separation of storage, processing, permissions, and flows across regions |
| **Cross-border transfer** | Event of transferring/granting access to data across borders under applicable law |
| **Home region** | Default processing region per tenant, subject, or dataset policy |
| **Tenant isolation** | Data and permission boundaries across organizations/customers |
| **Data plane** | Components directly storing, processing, or transmitting business data |
| **Control plane** | Components managing identity, policy, configuration, deployment, or monitoring |
| **Policy resolver** | Service querying authoritative sources for active policies/regions |
| **Region-aware routing** | Routing based on vetted data boundaries, not merely proximity |
| **Data classification** | Grouping data by category, sensitivity, subject, purpose, and region |
| **Data lineage** | Map of data sources, transformations, copies, and recipients |
| **Purpose limitation** | Processing only for defined purposes and conditions |
| **Data minimization** | Collecting, using, transmitting, and retaining only necessary/appropriate data |
| **ABAC/RBAC** | Attribute/context-based and role-based access control |
| **Egress policy** | Rules permitting/blocking data leaving toward a destination |
| **Data contract** | Technical spec of fields, scope, source, destination, and conditions |
| **KMS** | Key management service; must check where keys and plaintext are used |
| **BYOK/HYOK** | Customer-involved key management models; do not guarantee processing location alone |
| **Replica/CDC** | Copies/change-data-capture streams that can carry data across regions |
| **Queue/DLQ** | Queues and dead-letter stores capable of holding/replaying payloads |
| **HA/DR** | High availability / disaster recovery; must be designed within geographic scope |
| **RPO/RTO** | Recovery Point Objective / Recovery Time Objective |
| **Failover** | Switching operational systems to backup resources |
| **Dual-write** | Writing concurrently to multiple places during migration or architecture |
| **CDN/edge PoP** | Caching/processing layer at network PoPs potentially holding data/metadata |
| **Subprocessor** | Downstream processor in the provider chain under applicable conditions |
| **Remote access** | Person/entity accessing data remotely; requires permission and location review |
| **DSAR** | Data Subject Access Request / rights request under applicable law |
| **Data resurrection** | Deleted/stale data reappearing via backups, caches, queues, or retries |
| **PIA/DPIA** | Privacy / Data Protection Impact Assessment methods where applicable |
| **KRI/KCI/KPI** | Key Risk / Control / Performance Indicators |
| **Evidence scope** | Exact boundaries of what evidence actually proves |
| **Residual risk** | Remaining risk after verified controls |

**Remember:** **regional data segregation is not merely picking a database region**. You must establish **vetted scope**, classify data and derivatives, control **storage, processing, and who can access**, enforce policies at resources/egress, govern **backups–DR–queues–analytics–vendors–remote access**, verify under failure conditions, and reconcile individual lifecycles and rights.

### Guiding References

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — framework for governing privacy risks, accountability, and data processing activities.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — reference control families for access, system communications, contingency planning, and privacy.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/final) — reference contingency planning and recovery testing; verify version when applying.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object, action, context permissions, and least privilege.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — controlling data inside logs and evidence.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — API risks, object authorization, and access controls.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — EU framework source, including Chapter V conditions on transfers to third countries/international organisations where applicable.
- [European Data Protection Board — International Transfers](https://www.edpb.europa.eu/sme-data-protection-guide/international-data-transfers_en) — guiding documentation on transfers in the GDPR context.

> **Application Note:** This is architectural and privacy-governance training material, **not legal advice, a transfer approval decision, or an audit conclusion**. Transfer definitions, storage/transfer/access conditions, impact assessments, safeguard mechanisms, durations, exceptions, and recipient obligations must be determined by applicable laws, contracts, roles, data categories, and specific activities at the time of application. Never use a cloud region label, a YAML policy, or a sandbox PASS test to assert all copies, subprocessors, access paths, and processing operations are fully compliant.
