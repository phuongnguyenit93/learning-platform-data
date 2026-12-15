# Defining the Asset Boundary

## Lesson Objectives

Before writing “must authenticate,” “must encrypt,” or “must have backups,” the development team needs to know which assets are being protected, where those assets appear, and who can act on them. Looking only at the primary database can cause security requirements to miss the same data once it enters export files, search indexes, logs, or backups.

In the Context and Scope chapter, **asset boundary** is used to denote the boundary defining the scope of an asset needing protection, along with the points where protection conditions, access permissions, or management responsibilities change. This is a practical approach for requirements specification; one should not assume every organization uses this term in a single uniform template.

This lesson helps you:

- Identify business assets, supporting assets, and data representations.
- Distinguish the asset boundary from the system boundary, trust boundary, and network boundary.
- Trace assets from creation through sharing, backup, recovery, and deletion.
- Record owners, custodians, permission scopes, and assumptions at each boundary.
- Translate boundary analysis results into verifiable requirements for authentication, authorization, data, logging, and recovery.

The running example is a customer support portal serving multiple enterprises. Names, time bounds, and policies in the example are illustrative assumptions that must be confirmed by business owners before use in a real product.

## 1. What Questions Does an Asset Boundary Answer?

### 1.1. An Asset Is More Than a Server or Database Table

An **asset** is anything of value to the organization that requires protection in the context under review. One can start with two categories:

| Category | Examples | Why Include in Analysis? |
|---|---|---|
| Business assets | Support request content, attachments, customer lists, ability to accept requests | Directly tied to customer service objectives and business impact |
| Supporting assets | Service accounts, decryption keys, permission configurations, storage repositories, backups, audit trails | Determine the ability to access, process, recover, or prove activity on business assets |

An asset can be information or the capability to deliver a service. For instance, “ability to accept support requests” requires attention to availability and cannot be fully described solely by a list of database columns.

Assets must also be distinguished from consequences. Damage to customer reputation is a consequence to weigh during risk assessment; a data flow diagram typically represents specific support request content or export files to pinpoint where that consequence can arise.

### 1.2. Describing the Boundary in Verifiable Terms

A useful asset boundary description should clarify:

1. **Subject:** Which data or capabilities constitute the asset, and what variants and copies exist?
2. **Usage scope:** Which customer, tenant, project, or process does the asset belong to?
3. **Principals and actions:** Who may read, create, modify, export, share, recover, or delete it?
4. **Locations and flows:** Which components, services, and recipients does the asset pass through?
5. **Lifecycle:** When is the asset created, modified, expired, retained, or disposed of?
6. **Responsibility:** Who decides how it is protected, and who implements, operates, and verifies it?
7. **Points where protection conditions change:** When does the asset leave the current domain of control or require a different policy?

For example, “support data lives in our database” is not enough. You need to know whether data goes into email, where export files are stored, whether a user whose permissions were revoked can still download them, and whether a restore reintroduces deleted data.

## 2. Distinguishing Types of Boundaries

A diagram may contain multiple overlapping boundary types. A single enclosing box should not be used to conclude that all components inside share the same permissions or trust level.

| Boundary Type | Primary Question | Example in the Support Portal |
|---|---|---|
| Asset boundary | Where do the asset's scope and protection conditions change? | Support ticket content gains an additional copy in an export file |
| System boundary | Which components is the team designing or modifying? | The support portal consists of API, worker, database, and file store |
| Trust boundary | Where do data or identities cross between domains with different trust assumptions? | Browser sends requests to API; service calls email provider |
| Network boundary | Which network zones do connections traverse? | From public network into API gateway |
| Tenant boundary | Which customers' permissions and data must be isolated? | Tenants A and B share one database but must not read each other's data |
| Responsibility boundary | Which party sets policy and which operates the system? | Product team decides email content; provider handles delivery |

Two tenants can share the same server, table, and network zone while still having a mandatory authorization boundary. Conversely, two services in two network zones do not automatically constitute two different business assets.

Encrypting data in transit addresses only part of the protection conditions on the transmission channel. It does not prove the recipient is authorized to read the data. Similarly, placing a file store in the same infrastructure account as the API does not mean every service account should read every object.

## 3. Scoping from Business Processes

### 3.1. Example Context

The support portal serves multiple enterprises; each enterprise is a **tenant**, meaning a separate data and authorization scope. Enterprise employees create support tickets, upload attachments, communicate with support staff, and export ticket lists to files.

Within the design scope are:

- Web UI and ticket-processing API.
- Worker executing asynchronous data export jobs.
- Database, search index, and attachment/export file store.
- Email notification functionality via an external provider.
- Operational logs, audit logs, backup mechanisms, and recovery procedures.
- Related service accounts, access secrets, and administrative interfaces.

The identity provider and email provider are external dependencies. The team does not design their full internals, but interfaces, exchanged data, permissions granted to them, and behavior when they fail remain part of what must be specified.

### 3.2. Business Outcomes to Protect

The product owner in the example confirms four objectives:

1. Users access only data within their authorized tenant and job scope.
2. Exports or notifications do not expose content to unauthorized recipients.
3. Investigations can determine who read, exported, or modified sensitive data based on selected events.
4. Services and data can be recovered without breaking tenant isolation or reopening revoked permissions.

Only from these objectives are the assets and flows to review identified. This avoids two extremes: merely listing existing servers, or expanding scope to all enterprise assets without tying them to a specific process.

## 4. Building an Asset Inventory and Copy Relationships

### 4.1. Separating Logical Assets from Physical Storage

“Support ticket content” is a logical information asset. It may be represented as a database record, a document in a search index, a row in an export file, or a snippet in an error log.

Each representation may require different rules for permissions, lifetime, deletion, and recovery. Protection conditions must not automatically weaken just because data has been copied or reformatted. However, representations sharing the same policy can be grouped provided their storage locations and access paths remain traceable.

An initial inventory for the example:

| ID | Asset | Representations or Usage Locations | Policy Owner in Example | Attributes of Concern |
|---|---|---|---|---|
| AS-01 | Ticket content and contact info | Database, API, search | Customer service data owner | Cross-tenant confidentiality, content accuracy, authorized access |
| AS-02 | Attachments | Object store, upload/download flows | Customer service data owner | Ticket-scoped permissions, no unintended public exposure |
| AS-03 | Data export results | Temporary files, result store, download links | Customer service data owner | Export scope, downloader, expiration, temporary copy cleanup |
| AS-04 | Identities and permission policies | Session info, tenant memberships, permission configs | Access management process owner | Integrity, permission revocation, no self-asserted permissions |
| AS-05 | Audit trail | Audit store and lookup tools | Service owner with InfoSec focal point | Sufficient evidence, restricted modification/deletion, data minimization |
| AS-06 | Backups and recovery capability | Backup store, recovery environment, runbooks | Service owner | Recoverability, backup protection, maintaining correct access policies |
| AS-07 | System secrets and keys | Secret store, encryption keys, integration credentials | Key management and operations focal point | Used only by rightful identities, controlled issuance and revocation |

Roles in the table are illustrative assignments for this lesson, not conclusions about legal data ownership. Real projects must distinguish the policy decision-maker, data custodian, and technical operator.

### 4.2. Recording Source and Derived Data Relationships

For each copy, know:

- Where it gets data from, at what point in time, and under what permission scope?
- Does it contain all or part of the original asset; does it add fields or combine data from multiple sources?
- Are modifications or deletions of the original asset reflected in the copy, and within what timeframe?
- Is it considered an authoritative source or solely a derived copy?

For example, a search index speeds up queries but may update more slowly than the database. If permissions are checked solely using stale permission data in the index, a permission change might not take effect as expected. In that case, specify when permissions must take effect and enforce checks at the appropriate access point.

An export file can aggregate thousands of tickets into a single easily downloadable object. Even if fields do not change, aggregation scope and copyability make leakage consequences different from reading a single ticket. Risk assessment of aggregated data should not be skipped.

## 5. Tracing Assets Through Flows and Lifecycle

### 5.1. Context Diagram for Finding Paths

```mermaid
flowchart LR
    U["Tenant user"] --> UI["Browser"]
    IDP["Identity provider"] --> API
    subgraph SYS["Support portal system scope"]
        API["API"] --> DB["Ticket database"]
        API --> OBJ["Attachment store"]
        DB --> IDX["Search index"]
        API --> JOB["Export job queue"]
        JOB --> W["Data export worker"]
        W --> DB
        W --> EXP["Export result store"]
        API --> AUD["Audit store"]
        W --> AUD
        DB --> BAK["Backup store"]
        OBJ --> BAK
    end
    UI --> API
    EXP --> DL["Download permission check point"]
    UI --> DL
    DL --> UI
    API --> MAIL["Email provider"]
    MAIL --> REC["Recipient mailbox"]
```

This diagram illustrates only primary paths to prompt questions. Arrows do not imply all access directions are permitted. The system boundary box also does not claim internal components share the same trust level. Keys, configurations, caches, administration, and recovery environments must still be added to the inventory even if not all are drawn on one figure.

### 5.2. Points Requiring Boundary Markers

| ID | Transition or Change Point | What Must Be Clarified |
|---|---|---|
| B-01 | Browser → API | How is identity verified, which data is client-asserted, where is the tenant determined? |
| B-02 | Tenant A ↔ Tenant B data in shared infrastructure | Where are permissions bound to objects, and do all query paths preserve isolation? |
| B-03 | API → queue → worker | How are tenant context, job scope, and requester identity preserved? |
| B-04 | Worker → export file → download point | Who may download, what expiration applies, how does permission revocation take effect? |
| B-05 | System → email provider → mailbox | Which fields are sent, where do recipients come from, how are external copies managed? |
| B-06 | Business flow → logs/audit | Which data is logged, who may read it, do any secrets enter logs? |
| B-07 | Live data → backups → recovery environment | Who may restore, are keys still usable, how are permissions and deletion states re-applied? |

B-02 is a logical boundary even if no separate network connection exists. B-03 involves transferring context over time: when the worker runs, permissions or object state may differ from when the user created the job.

### 5.3. Do Not Stop at the Active State

The lifecycle must examine at least these stages:

> Creation/collection → processing → retention → sharing/export → archival/backup → recovery → expiration/deletion.

At each stage, ask about data **in transit**, **at rest**, and **in use** where relevant. An export file may temporarily appear on the worker's disk before being placed into the result store. A processing error may generate a dump containing ticket content or tokens. These copies must be identified if the actual flow produces them.

Similarly, deleting a primary record does not prove all copies have disappeared. Handling must be defined for indexes, caches, export files, backups, and copies already downloaded outside the system by users. Each category has different control limits and lifecycle policies.

## 6. Process for Defining the Asset Boundary

### Step 1: Choose the Process and Outcomes to Protect

Write a specific scope sentence, such as: “Define the asset boundary for creating, reading, attaching files to, and exporting support tickets across tenants, including related administration, audit, and recovery.”

State the version or design milestone under review. Requirements applying only to future versions must be marked to avoid letting a diagram describe a non-existent architecture as if it were already deployed.

### Step 2: List Assets and Principals That Can Act on Them

Start from business assets and trace to supporting assets. Include users, support staff, administrators, workers, integration accounts, and recovery operators.

Distinguish the **policy owner** from **identities with technical access**. A service account may read the database to perform its assigned job, yet that does not give it authority to decide to share data with another party.

### Step 3: Trace Paths and Representations

For each flow, record source, recipient, data fields, format, transmission method, and temporary storage locations. Trace both response paths and related error flows rather than drawing only inbound requests.

For example, in the data export flow: API receives request → creates job → worker reads data → creates temp file → stores result → notifies completion → user downloads → expires/deletes. Each step can create a new copy or a new authorization decision.

### Step 4: Mark Where Policies or Permissions Change

Place a boundary whenever there is a change in tenant, principal, usage purpose, sensitivity level, storage location, responsible party, or lifecycle stage. You do not need to split an asset into individual bytes or every processing function; detail must suffice to pinpoint requirements and verification points.

If two copies use different permissions, retention periods, and deletion mechanisms, they should have separate entries or explicitly documented variants. If all protection attributes are identical, they may be merged while still listing every location where they appear.

### Step 5: Separate Facts, Assumptions, and Undecided Items

A note such as “bucket is not public” requires configuration evidence or access testing during verification. During initial design, record it as a condition to achieve rather than a proven fact.

Unanswered questions need assigned owners, such as: “Can support staff view all tenants?”, “Do emails contain ticket contents?”, “How long are backups retained?”. Do not pick convenient answers just to finish the diagram.

### Step 6: Attach Risk Scenarios and Requirements to Each Transition Point

At B-03, ask: if the worker receives a tampered tenant, which assets are exposed? At B-07: if an old permission configuration is restored, who regains revoked permissions? From there, write requirements for server behavior, data scope, and outcomes when verification conditions are unavailable.

There is no need to turn every arrow into an independent requirement. One requirement can cover multiple points provided it lists the scope and evidence for each critical path.

### Step 7: Finalize Responsibilities and Re-evaluation Conditions

Business owners confirm assets and consequences; architects and developers confirm paths; operations confirm logs, backups, and recovery; testers define how evidence is collected. The authority able to accept residual risk must be explicitly named.

Deliverables should include the asset inventory, flow diagrams, boundary table, assumptions, exclusions, linked requirements, and list of undecided items. This is a versioned scope description, not evidence that every control is already operating.

## 7. Complete Description of One Boundary: Data Export Job

A line saying “export must be secure” is insufficient to design and test B-03/B-04. The boundary can be specified with the following record:

```text
Boundary ID: B-EXPORT
Process: Export support ticket list
Source asset: AS-01, ticket data authorized for export
Newly created asset: AS-03, result file and related temporary copies
Source / destination: API -> queue -> worker -> result store -> download point
Policy decision maker: Customer service data owner
Technical principals: Requester, API, worker, download service
Data scope: One tenant and set of tickets within valid export permissions
Context to preserve: Job ID, requester identity, tenant, validated filters
Authorization decision points: Job creation, execution start, start of each download request
Illustrative policy:
  - Do not accept tenant or permissions asserted solely by the client.
  - Worker must not expand the dataset beyond the authorized scope.
  - If permissions are narrowed, the job must not proceed with the older broader scope.
  - Result links expire 15 minutes after issuance.
  - A new download request must be denied after permission revocation has been committed.
  - Temporary and result files must be deleted within 60 minutes after job completion.
Failure behavior: Do not release file when permission scope cannot be verified
Required evidence: Two-tenant test, permission revocation, expiration, deletion, and audit reconciliation
```

The 15-minute and 60-minute bounds are illustrative decisions. They measure two different things: link validity duration and copy retention duration on the system. A file still existing does not mean the link must remain usable; an expired link also does not prove the file has been deleted.

In the example, if permissions change before the worker runs, the worker must cancel the job or narrow it according to an approved rule and report the outcome clearly. It must not retain the older dataset broader than current permissions. Generated files must also pass permission checks at the download point; merely writing an identity into file metadata does not enforce this policy.

Revocation requirements apply to **new download requests initiated after the permission change has been committed**. Terminating in-flight download streams or controlling already downloaded copies is a separate scope requiring separate decisions. Defining this point in time helps prevent the team from promising a level of control the actual download mechanism does not provide.

If using direct access links to the file store, the team must prove that mechanism satisfies the stated revocation conditions. If not, either change the architecture—such as routing through an authorization check point—or propose a policy change to the decision authority. Never treat an unguessable or signed URL as equivalent to a user's current permissions.

## 8. Turning Boundaries into Requirements and Verification Criteria

Boundaries indicate **where** and **on which assets** protection is needed. Requirements must additionally state **conditions**, **mandatory behavior**, **failure outcomes**, and **acceptance evidence**.

| Requirement ID | Boundary and Risk | Illustrative Mandatory Behavior | Acceptance Evidence |
|---|---|---|---|
| AB-REQ-01 | B-01/B-02: scope spoofing or cross-tenant reading | Server authenticates identity and checks permissions by tenant, object, and action; denies access when authorization basis is missing | Use tenant A identity to directly call API, search, and download tenant B files; no B data returned |
| AB-REQ-02 | B-03/B-04: worker or download link privilege escalation | Preserve trusted job context; check permissions at points stated in B-EXPORT; enforce link expiration and deletion bounds | Modify tenant in input, revoke permissions before run/download, check time boundaries and temporary copy existence |
| AB-REQ-03 | B-05: leakage via outbound notifications | Under the example policy, email contains only notification code and portal link; no ticket content or attachments; link does not replace authentication and authorization | Capture payload at email send interface, inspect notification templates, and try opening link with an unauthorized identity |
| AB-REQ-04 | B-06: missing evidence or data exposure via logs | Audit export result creation/download, permission changes, and recovery events; log actor, tenant, object, action, outcome, timestamp, and link ID; do not log tokens or full ticket content | Reconcile actions with events, verify mandatory fields, and search for sample prohibited data/secrets |
| AB-REQ-05 | B-07: restore reopens expired permissions or data | Before opening access to restored copies, apply confirmed permission changes and deletion states per reconciliation procedure | Restore old backup, reconcile against surviving change sources, and retry revoked identity |
| AB-REQ-06 | AS-06/AS-07: backups and keys used outside intended purpose | Standard application accounts cannot download/delete backups; only recovery roles receive necessary permissions for backups and keys, with action auditing | Test permissions by identity and run recovery drills using authorized roles |

The requirements in the table are starting points for further decomposition against the real architecture. For example, AB-REQ-05 needs to identify which source recording permission changes and deletions survives when the primary system is lost. If that source is also lost, the team must state recovery limits, impact, and handling decisions; one cannot merely write “restore latest permissions” and treat the problem as solved.

For availability, the asset boundary also helps identify the set of components needing recovery. Restoring the database without the attachment store, decryption keys, or permission configuration can leave the support process unusable. Recovery time and recovery point objectives must align with agreed business capabilities and be verified through drills.

## 9. Clearly Documenting In-Scope, Exclusions, and Dependencies

### 9.1. Out-of-System Items Can Still Be in Requirements Scope

The email provider is outside the system boundary, yet the sending interface, sent content, integration identity, and error handling still need requirements. Writing only “email is the third party's responsibility” will cause the team to miss its most important decisions: what data to send and to whom.

For each dependency, state:

- Which assets or data fields are passed to that party.
- Which permissions that party receives, under which identity, and how they are revoked.
- Which commitments or evidence are needed regarding retention, access, and incident handling.
- How the system behaves when the dependency does not respond or returns invalid results.
- Who monitors changes that may affect security assumptions.

### 9.2. Exclusions Must Have Reasons and Owners

| Item | Appropriate Scope Statement | Portion Still Needing Handling |
|---|---|---|
| Email provider platform internals | Not directly designed by product team; monitored via vendor management focal point | Payload minimization, integration permissions, evidence, and failure behavior |
| Files already downloaded by users to devices | Beyond the portal's direct deletion reach once download completes | Export/download grant conditions, dataset limits, event logging, and usage policies |
| Testing environments | May be a separate system with its own operations team | If receiving production data, must have dedicated ownership and requirements for transferred copies |
| Unreleased future features | Not assessed as currently existing features | Record re-evaluation condition when feature enters scope |

Excluding an implementation portion does not exclude business consequences. If no party accepts responsibility, that portion is an unresolved gap, not an accepted exception.

## 10. Common Mistakes That Erode Asset Boundaries

### Counting Only Tables and Servers

This approach misses business services, privileged accounts, keys, background jobs, export files, and derived data copies. Start from business assets and trace where they appear.

### Treating Same Network as Same Permission

An internal worker may have overly broad permissions or receive a tampered job. An internal address does not replace service identity authentication, job scope checks, and data authorization.

### Treating a Tenant ID in a Request as Proof

A client-supplied tenant ID is merely input. The server must verify the principal's relationship to the tenant and object. This rule must continue to be upheld as data moves into queues, search, and file exports.

### Assessing Primary Data While Ignoring Logs and Backups

An audit store or backup may aggregate data from multiple tenants under a different administrative permission. That aggregation and shift in accessing principal create boundaries requiring additional specification.

### Encrypting While Ignoring Key Storage

If the same identity can retrieve both the copy and the decryption key without needing to for its task, effective access scope may be broader than design intent. Key assets and how key usage is authorized must be analyzed alongside the protected data.

### Marking “Deleted” Without Specifying Which Copy

Distinguish deletion from live data, disabling links, deleting temporary files, backup expiration, and handling during recovery. Do not assume that because one copy is no longer readable, all copies have been eliminated.

### Locking the Diagram Once and Never Updating It

A new feature such as centralized search, bulk export, adding a vendor, or using real data in testing can alter asset paths. The inventory and related requirements must be reviewed as actual changes occur.

## 11. Applied Exercise

A team wants to add a bulk attachment download feature. The API receives a list of ticket IDs; a worker bundles the files into an archive, stores it in the result store, and sends a notification email.

Perform the following:

1. List source assets, newly created assets, and supporting assets to examine.
2. Draw the flow from job creation to downloading and deleting the archive; add places where temporary copies exist.
3. Mark boundaries for tenants, user permissions, worker permissions, and the email provider.
4. Write a requirement for the scenario where the ticket ID list partially belongs to another tenant.
5. Choose a policy for when a user loses permissions after the job starts but before downloading. State the exact effective time and verification method.
6. State what must be done when restoring a backup containing result files that had expired before the incident.

**Self-Check Hints:** AS-02 is the source asset; the archive and temporary copies are new variants of AS-03. The worker must check scope on every bundled object, not only check whether the user has permission to use the feature. The team must decide whether to reject the whole job or produce an authorized subset with clear notification; neither approach may put unauthorized data into the file.

Notification emails continue to follow AB-REQ-03. The download point must preserve the chosen permission revocation policy. Expired files must not become accessible again merely because they exist in a restored backup. These decisions must link to requirements and test cases rather than being represented only by a boundary box on a diagram.

## 12. Asset Boundary Handover Checklist

- [ ] The process, protection objectives, and design milestone under review are documented.
- [ ] Business assets, supporting assets, and policy decision-makers are identified.
- [ ] Primary copies, derived data, temporary files, logs, and related backups are identified.
- [ ] Each flow records source, recipient, transferred data, and executing principal.
- [ ] Tenant, authorization, trust, and responsibility boundaries are clearly distinguished.
- [ ] Authorization decision points in asynchronous jobs are defined.
- [ ] Expiration, deletion, and recovery conditions exist for each copy type needing management.
- [ ] Secrets, keys, and administrative permissions are treated as assets requiring protection.
- [ ] External dependencies have responsible owners and interface requirements.
- [ ] Assumptions, undecided items, and exclusions are recorded separately.
- [ ] Each critical boundary links to risks, requirements, and verification evidence.
- [ ] Scope confirmers and mandatory re-evaluation conditions on system change are established.

The target output is a description capable of answering: which assets are being protected, where they go, who can act on them, where policies change, and how each boundary is proven to hold. From there, security requirements have a clear scope for design, implementation, and testing across the entire development lifecycle.
