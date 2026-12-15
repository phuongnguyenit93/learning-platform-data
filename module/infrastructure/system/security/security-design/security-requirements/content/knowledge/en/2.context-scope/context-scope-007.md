# Defining the Trust Boundary

## 1. Trust Boundaries Help Place Security Requirements in the Right Spots

A system can have many layers of protection and still suffer an incident if a component receiving data trusts unverified assertions. An API might trust an organization ID sent by a browser; a background job might trust permissions written in a message; a support tool might exercise privileges broader than the customer scope needing assistance.

These situations share a common trait: data, identities, or privileges move from one context to another without re-examining trust assumptions.

A **trust boundary** is the line separating domains that have different trust assumptions, privileges, or control mechanisms. When a flow crosses this boundary, the team must determine what the receiver is allowed to trust, what it must verify, and what it must do if verification fails.

Defining trust boundaries supplies direct input to threat modeling and security requirements:

```text
Flow of data, identity, or privileges
                  |
                  v
Point where trust assumptions change
                  |
                  v
Abuse scenarios and risks
                  |
                  v
Security requirements and enforcement points
                  |
                  v
Acceptance criteria and verification evidence
```

After this lesson, learners can identify trust domains, mark transition points, record assumptions, and turn them into requirements for authentication, authorization, data, logging, and recovery.

## 2. Distinguishing Trust Boundaries from Other Boundaries

### 2.1. System Boundary and Trust Boundary

The **system boundary** identifies which components belong to the system under analysis. The **trust boundary** identifies where trust assumptions change.

A report-processing service may include an API, queue, background job, database, and file store inside the same system boundary. However:

- The browser sends data to the API across a trust boundary.
- The API dispatches a job for the background task to run under a different identity across a trust boundary.
- A query shifting from organization A's context to B's resources touches the customer isolation boundary.
- An operator restoring a backup into a new environment crosses operational privilege and data-lifecycle boundaries.

Trust boundaries can sit inside the system boundary or coincide with external interfaces. Drawing a system perimeter is insufficient to find every point needing control.

### 2.2. Network Location, Deployment Components, and Privilege Domains

| Demarcation Type | Examples | What Cannot Be Automatically Inferred |
|---|---|---|
| Network | Public network, application network, management network | Same network does not mean all requests are permitted |
| Deployment | Processes, virtual machines, processing clusters | Two isolated processes may share overly broad privileges |
| Organizational | Product team, operations, vendor | Same company does not mean same data-read permissions |
| Identity | Users, service accounts, pipelines | Successful authentication does not fully establish resource permissions |
| Data | Organization A, organization B, public data, restricted data | Same database does not eliminate isolation needs |
| Lifecycle | Serving data, backups, recovery environment | Old data may still contain expired secrets and permissions |

A change in network or deployment location is a signal to examine. Concluding a trust boundary exists must rest on differences in principals, permissions, data, and control assumptions.

### 2.3. Trust Domains Are a Modeling Tool

A trust domain groups components whose relevant assumptions are sufficiently similar for analysis purposes. Grouping depends on the level of detail.

At the context level, application services might be grouped into one domain. When analyzing report exports, separate the API, message sender, and jobs with data-read permissions. More detailed diagrams must explain why each transition point does or does not need additional controls.

One should not label a domain “trusted” and ignore all its inputs. Components inside a domain can still have bugs, misconfigurations, or process data originating from users.

## 3. What to Trust, Under What Conditions?

Trust must attach to a specific assertion. The API may trust that an identity service authenticated a user via an accepted mechanism; the API must still decide whether that user may read a particular report.

Analysis can follow these dimensions:

| Dimension to Examine | Question at Receiving Point |
|---|---|
| Origin | Who actually created this data or request? |
| Identity | Which evidence establishes the sending or represented principal? |
| Integrity | Could content have been altered between creation and receipt? |
| Authority | Which actions on which resources may the principal perform? |
| Owning organization | Which customer or organization do the data and request belong to? |
| Intended purpose | Is the assertion, token, or file intended for this receiving component? |
| Timeliness | Are permissions and data still valid at time of use? |
| Sensitivity | Is the recipient permitted to access these data fields? |
| Operability | When a dependency is unavailable, how does the receiver handle it? |

Three inferences commonly cause errors:

1. **“The connection is encrypted, so the content is valid.”** Channel protection does not by itself prove business permissions or data correctness.
2. **“Data came from the database, so it is safe.”** Data may have originated from user input or belong to another organization.
3. **“Messages sent by an internal service mean all instructions can be followed.”** The receiving service still needs to know authorized sources, action scope, and delegation context.

A check confirms only the properties it actually checks. Schema validation does not establish data-read permission; identity verification does not ensure a file belongs to the right organization.

## 4. Process for Defining Trust Boundaries

### Step 1: Choose the Function and Analysis Scope

Start with a concrete behavior such as “user requests generating and downloading their organization's report.” State related flows: login, job creation, background processing, result storage, file download, logging, and recovery.

Scope must cover paths that can affect confidentiality, integrity, or availability of the function, including administrative and release paths.

### Step 2: List Components, Principals, and Execution Privileges

For each component, record:

- Function and data processed.
- Identities used to receive requests, call services, or access data stores.
- Principals the component can act on behalf of.
- Effective privileges and permission-granting mechanisms.
- Who manages code, configuration, secrets, and operations.

Pay special attention to components capable of reading multi-organization data, altering permissions, or producing releases.

### Step 3: Draw Data Flows and Control Flows

Data flows show where content goes. Control flows show who can request or alter behavior.

For example, a pipeline may never receive report data in normal operations yet has permission to change API code. That flow directly impacts data protection levels and must enter the analysis.

For asynchronous processing, draw sender, queue, receiver, job status store, and result storage completely. Note explicitly that execution time may differ from when the user held permissions.

### Step 4: Find Where Trust Assumptions Change

Ask at every edge and data store:

- Does the principal or service identity change?
- Are execution privileges broader than the initiator's permissions?
- Does data cross between organizations?
- Is the destination controlled by another party?
- Does data shift from input into instructions, queries, or resource names?
- Can permissions be revoked while awaiting processing?
- Is content copied to logs, files, backups, or other environments?
- Which component relies on an assertion self-supplied by the sender?

Each answer pinpoints an item to evaluate. Then the team documents the rationale for establishing the boundary rather than mechanically marking every connection.

### Step 5: Examine Both Directions

Inbound crossings can spoof identities, request out-of-scope actions, or inject bad data into the system. Outbound crossings can expose data, issue bearer download links, or copy secrets into less-protected stores.

For instance, a report ID sent by a browser needs permission checks. A report download response also needs guarantees of rightful organization, rightful content, and not being cached in shared caches outside policy.

### Step 6: Record Assumptions, Responsibilities, and Failure Behavior

Every boundary needs an accountable owner and verifiable claims.

Instead of writing “queue is secure,” write:

> Only approved service identities may submit report export jobs. Operations manages send and receive permissions; development validates message structure, job references, and processing scope.

Next, describe whether to halt, deny, retry, or escalate to manual handling when permissions cannot be determined, messages are invalid, or the policy service is disrupted.

### Step 7: Link Boundaries to Threat Model and Requirements

Each critical boundary should trace to:

```text
Boundary ID
  -> assumptions and abuse scenarios
  -> risks
  -> security requirements
  -> enforcing components
  -> acceptance criteria
  -> evidence and owner
```

This checklist verifies whether an enforcement point actually exists for the requirement or only a sentence in documentation.

## 5. Example: Multi-Organization Report Generation Service

### 5.1. Context and Chosen Policy

Users belonging to organization A or B can request report generation according to their permissions. The API accepts the job, a background task reads data and writes the result file. Users download the file via the API.

In the example:

- The server establishes identity and membership from an authorized source.
- Permissions are checked at intake, before execution, and before publishing results.
- Every new download request must undergo permission checks per the agreed validity policy.
- The file store provides no public download paths.
- Components have dedicated service identities with task-scoped permissions.

These are the example's choices for boundary analysis. When applying to a product, the team must agree on policies matching actual business needs and risks.

### 5.2. Diagram of Transition Points to Examine

```mermaid
flowchart LR
    U["User browser"]
    I["Identity provider"]
    S["Support staff"]
    P["Release pipeline"]
    M["Log analysis store"]
    B[("Isolated backup store")]

    subgraph SYS["Logical system boundary: reporting service"]
        A["API"]
        Q["Queue"]
        W["Background job"]
        D[("Organization A and B data")]
        F[("Private file store")]
        L["Audit logging"]
    end

    U -->|"TB-01: input and identity"| A
    A -->|"TB-01: authorized return data"| U
    A <-->|"TB-04: identity assertions"| I
    S -->|"TB-08: support privileges"| A
    A -->|"TB-02a: job creation"| Q
    Q -->|"TB-02b: execution under different identity"| W
    A -->|"TB-03: permissions on each org's data"| D
    W -->|"TB-03: data read scope"| D
    W -->|"TB-03: write result by organization"| F
    F -->|"TB-03: content for API delivery"| A
    A --> L
    W --> L
    L -->|"TB-05: events crossing to log domain"| M
    D -->|"TB-06: backup data"| B
    B -->|"TB-06: controlled recovery"| D
    P -->|"TB-07: code and config changes"| A
    P -->|"TB-07: job changes"| W
```

TB labels mark points where trust assumptions change; the diagram does not depict all connections or controls.

TB-03 is a logical boundary for permissions and data-owning organization. It can exist within a single database or file store even without a corresponding network split.

Components inside the system boundary box must not be assumed to share the same permissions. TB-02a and TB-02b need separate examination because permissions to send messages, receive messages, and execute jobs may differ.

### 5.3. Illustrative Boundary Register

| ID | Transition Point | Assumption Requiring Verification | Typical Abuse Scenario |
|---|---|---|---|
| TB-01 | Browser to API | Input does not self-establish identity, organization, or permissions | Swapping report ID to read another organization's data |
| TB-02a/b | API, queue, and background job | Message source is authorized and job scope is not expanded | Making a broadly privileged task export data beyond requester's permissions |
| TB-03 | Principal to each organization's resources | All queries and files bind to rightful permission context | A's results returned to B via file store or cache |
| TB-04 | API to identity system | Assertions have proper issuer, audience, and validity | Accepting assertions intended for another service |
| TB-05 | Application to logging domain | Events suffice for traceability yet exclude prohibited secrets | Tokens or report contents copied into logs |
| TB-06 | Live data to backups and recovery | Permissions, integrity, and target environment are controlled | Restoring data into an environment with overly broad access |
| TB-07 | Pipeline to application | Only authorized principals can alter code and configuration | Altering config to bypass permission checks or export secrets |
| TB-08 | Support staff to admin functions | Privileges have purpose, scope, and trail | Using support privileges to arbitrarily read customer data |

An actual boundary register needs owners, enforcing components, requirements, and evidence links. The scenario list above is analysis input, not yet a complete threat model.

## 6. Deep Dive into Asynchronous Processing Boundaries

### 6.1. Separating Requester from Executing Identity

A background job may use a service account permitted to read data across multiple organizations. The user initiating the job is permitted to read only a smaller dataset.

If the job blindly follows any organization ID or query predicate from a message without verification, a user may trick a high-privilege component into acting outside its scope. This is the scenario where a privileged component is used to act on the wrong object or purpose.

Keep distinct:

- **Executing identity:** service account used to connect and perform the work.
- **Initiating principal:** person or system that requested report generation.
- **Organization context:** organization the job is permitted to process.
- **Action scope:** approved report type, data, filters, and limits.
- **Authorization decision points:** intake, execution, publication, and download.

Technical access permissions of a service account do not substitute for business permissions of the job.

### 6.2. A Job Identifier Does Not Grant Authority

A design may put only a job ID in the message while keeping established context in a server-managed state store. This reduces sensitive instructions in messages.

Even so, the receiver still needs to:

- Verify sender source and permission to use the message channel.
- Validate message structure, version, and data limits.
- Look up the job from a source with appropriate access permissions.
- Check current status, expiration, and permission policy.
- Prevent out-of-policy repeated execution when messages are redelivered.

An unguessable job ID reduces enumeration ability; processing decisions still require permission and state checks.

### 6.3. Permissions Can Change While Queued

Someone authorized at request creation may leave the organization before the job runs. Specifications must therefore pick exact times when permissions are effective.

In this example, the job re-checks permissions before reading data and before publishing results. When permissions cannot be established, results are not provided. The job may be retried according to specified limits and error states.

For new download requests, the team might agree on a maximum revocation delay of 60 seconds. This number is purely illustrative; it must tie to concrete invalidation or permission-refresh mechanisms and measurement methods.

Handling an already started download stream requires a separate policy if business demands mid-stream termination. Checking at download start does not guarantee immediate revocation of bytes already transmitted.

## 7. Turning Boundaries into Verifiable Requirements

### 7.1. Authentication: Accept Only Appropriate Assertions

**SEC-ID-01 — relates to TB-01 and TB-04**

The API shall verify identity assertions per the chosen integration mechanism, including allowed issuer, validity, and intended audience. Self-asserted data in requests shall not serve as the sole basis establishing identity or permissions.

**Acceptance Criteria:**

- Valid assertions are handled per policy.
- Assertions with wrong issuer, wrong audience, expired, or unverifiable do not grant access to protected data.
- When the verification mechanism fails, the API applies specified deny or pending behavior rather than self-granting permissions.

**Evidence:** integration test results and verification configuration matching the release version.

**Owner:** teams responsible for identity integration and the API.

### 7.2. Authorization: Bind Actions to Organizations and Resources

**SEC-AUTHZ-01 — relates to TB-01, TB-02, and TB-03**

The API and background job shall process resources only when the principal holds appropriate permissions within the owning organization. User-supplied organization IDs, report IDs, or roles shall be reconciled against a trusted policy source.

Permission checks shall cover data reading, job creation, result publication, and file downloads per the agreed timing policy.

**Acceptance Criteria:**

- User A cannot generate reports from B's data by modifying IDs or filters.
- Jobs do not expand scope simply because the service account has broad read permissions.
- Users losing permissions are denied at specified milestones.
- Caches and file identifiers do not mix results across organizations.

**Evidence:** permission matrix across API, jobs, and download paths; tests changing permissions between stages.

**Owner:** reporting service team, in coordination with authorization policy team.

### 7.3. Messaging: Limit Sources and Job Content

**SEC-MSG-01 — relates to TB-02a and TB-02b**

Only approved identities may send or receive jobs. Receivers shall validate message structure, limits, and job references; messages shall not grant additional permissions beyond the context established by the server.

**Acceptance Criteria:**

- Unpermitted identities cannot send or receive jobs.
- Malformed, out-of-bounds, or invalid-job-reference messages do not lead to data exports.
- Redelivered messages do not produce behavior exceeding duplicate-handling policy.
- Tampered roles or organization IDs in messages do not expand processed data.

**Evidence:** channel permission configuration inspection and receiver tests, including fault and redelivery cases.

**Owner:** background job team and messaging channel operations team.

### 7.4. Data: Control Content and Destinations

**SEC-DATA-01 — relates to TB-01, TB-03, and TB-05**

Result files shall contain only data within authorized scope. Files shall be stored with appropriate access permissions, served via authorization-checked download paths, and handled per approved retention limits.

Report contents, tokens, and secrets shall not enter logs or diagnostic outputs outside the permitted data list.

**Acceptance Criteria:**

- Compare file contents against allowed datasets and fields for the respective organization.
- Accessing the file store with an unpermitted identity is denied.
- Unauthorized download requests receive no file data.
- Success and error cases produce no prohibited data in logs.
- Expired files are no longer served per policy; cleanup failures have specified detection mechanisms.

**Evidence:** file content inspection, file store configurations, download permissions, events, and expiration jobs.

**Owner:** reporting service team, data owner, and operations.

### 7.5. Logging: Protect Traceability Too

**SEC-LOG-01 — relates to TB-05 and TB-08**

Export, download, access-denied, and support-privilege operations shall generate events per audit policy. Events shall identify timestamp, principal, organization, action, object, and outcome within loggable scope.

Event data from untrusted sources shall be treated as data to prevent corrupting log structure or display. Permissions to read, modify, and delete the audit store shall be separated per policy.

**Acceptance Criteria:**

- Events can be correlated from API request to job and outcome.
- Data containing newlines or control characters cannot forge an independent audit event.
- Application accounts lack arbitrary permission to alter audit history if prohibited by policy.
- When the logging channel is disrupted, the system handles it per agreed buffering, alerting, or operation-halting mechanisms.

**Evidence:** sample events, structure-corruption tests, permission configurations, and outage tests.

**Owner:** application team and operational audit team.

### 7.6. Recovery: Do Not Carry Over Old Environment Assumptions Blindly

**SEC-REC-01 — relates to TB-06**

Recovery shall be executed by authorized principals into an environment with appropriate access permissions and integrity verification before serving. Recovery scope shall include required data, keys, and configurations.

Permission states or secrets inside an old backup shall not be assumed current by default. The team shall specify how to handle revoked permissions, rotated secrets, and data no longer permitted to be served.

**Acceptance Criteria:**

- Unauthorized principals cannot read or restore backups.
- Recovery environment does not inadvertently expose data out of scope.
- Data and required dependencies are verified before switching to serve.
- Reconciliation or re-application of current permission policies can be executed per procedure.
- Drills measure agreed recovery time objectives and data loss limits.

**Evidence:** drill reports, permission checks, measurement milestones, recovery data points, and policy reconciliation results.

**Owner:** operations team, coordinating with data owners and authorization policy team.

## 8. Illustrating Context Preservation Across Boundaries

The pseudocode below illustrates authorization decision placement in the example's policy. It does not fully describe a real implementation.

```text
When API receives a request:
    principal = verify_identity(request)
    tenant = establish_organization_from_trusted_relationship(principal, request)
    input = validate_structure_and_limits(request)

    scope = policy.allow_export(principal, tenant, input)
    if scope not permitted:
        deny_and_record_event()

    job = save_job_server_side(
        principal = principal.id,
        organization = tenant.id,
        scope = scope,
        status = pending
    )
    send_message_using_authorized_identity(job.id)

When job receives a message:
    verify_source_and_validate_message(message)
    job = read_job_from_protected_store(message.jobId)
    check_status_expiration_and_idempotency(job)

    scope = recheck_permissions(job.principal, job.organization, job.scope)
    if permissions cannot be established:
        do_not_publish_result()
        handle_error_per_policy()

    data = read_data_within_scope(scope)
    file = create_private_file(data)
    recheck_permissions_before_publishing(job)
    publish_result_reference(job, file)

When API receives a download request:
    principal = verify_identity(request)
    result = read_result_metadata(request.reportId)
    check_current_download_permission(principal, result)
    return_content_per_policy(result)
```

Three things must remain clear when translating to design:

- User-supplied references locate resources, after which permissions must still be checked.
- Query scoping must be enforced while reading data, not merely recorded in job metadata.
- Authorization check failures must never let the flow proceed to publish or return data.

Consistency during concurrent permission changes must be designed per agreed validity limits. A single isolated check does not guarantee subsequent operations always use the latest permission state.

## 9. Verifying Boundaries with Targeted Scenarios

Testing should originate from assumptions at transition points. The table below illustrates targeted verifications:

| Scenario | Boundary | Expected Observation |
|---|---|---|
| Send identity assertion not intended for API | TB-04 | Does not create an authorized context to read reports |
| Alter organization ID or report ID in request | TB-01, TB-03 | Receives no data outside permission scope |
| Use unpermitted identity to submit a job | TB-02a | Channel denies and no export is generated |
| Send message with altered permission data | TB-02b | Receiver does not treat that data as self-granting permission |
| Revoke permissions while job is queued | TB-02, TB-03 | Execution and publication checkpoints obey chosen policy |
| User B downloads A's result | TB-01, TB-03 | Receives neither A's file nor report content |
| Input data containing newlines in logged field | TB-05 | Does not forge an independent audit event in storage or display |
| Log channel outage | TB-05 | Behavior matches specified channel-loss policy |
| Restore backup containing old permissions or secrets | TB-06 | Check and update steps run before serving |
| Support staff exceeds approved scope | TB-08 | Denied or requires proper grant workflow; trail exists |
| Unauthorized pipeline requests release | TB-07 | Cannot change code or configuration in target environment |

Authorized cases must be added to confirm controls do not break legitimate flows.

Behavioral testing should accompany design and configuration checks. For example, testing one unauthorized request does not prove no account has access to the file store. Reports must describe tested scope and corresponding configuration evidence.

## 10. Assumptions, Owners, and Evidence

A boundary record can use the following structure:

```text
Boundary ID:
Flow and direction:
Source domain and destination domain:
Initiating principal and executing identity:
Data, resources, and privileges crossing:
What receiver is permitted to trust:
What must be verified at receiving point:
Assumptions and confirmation basis:
Abuse scenarios and risks:
Requirements and enforcing components:
Behavior when verification fails:
Acceptance criteria and verification method:
Owner, evidence, version, and review date:
```

Condensed example for TB-02b:

| Attribute | Illustrative Content |
|---|---|
| Source and destination | Job channel to export worker |
| Privilege shift | From user request to service account able to read broader data |
| Conditionally trusted | Job exists in server-managed store and was created via permitted workflow |
| Must verify | Message source, structure, job status, organization, and current permissions |
| Risk | Worker exports data beyond initiating principal's scope |
| Requirements | SEC-AUTHZ-01 and SEC-MSG-01 |
| Owner | Background jobs team; operations owns channel permissions |
| Evidence | Permission tests, message handling, identity configs, and access permissions |

Evidence must tie to code version, configuration, and boundary model. Old test results may no longer apply after changing service identities, queue permissions, or revocation policies.

## 11. Maintaining Boundaries Across the Development Lifecycle

### 11.1. During Analysis and Design

Find boundaries when mapping data flows and threat models. Establish requirements before committing to architectures dependent on those assumptions.

If a design requires letting a job use broad permissions, explain how actions are bounded to the initiating principal and how that is verified. Unknowns must have assigned owners.

### 11.2. During Implementation and Testing

Each boundary-related task should point to requirements, enforcement points, and evidence. Code and configuration reviews must check paths that could bypass controls, such as direct file downloads, support tools, or job re-runs.

Automated scan results help for the bug classes they check. They do not replace verifying organization-scoped permissions or job delegation context.

### 11.3. During Release and Operations

Verify actual configurations of identities, permissions, file stores, logging, and backups. A sound design can still be invalidated by an overly privileged operational account or a new access path.

Monitor denial events, privileged activities, failed jobs, and recovery drills. Incidents or configuration drift must feed back into threat models and requirements.

### 11.4. When Changes Occur

Changes typically requiring boundary review include:

- Adding partners, webhooks, or identity providers.
- Switching API file downloads to direct download links.
- Splitting background jobs, adding queues, or sharing data to analytics systems.
- Merging service accounts or expanding pipeline privileges.
- Changing permission policies, revocation methods, or validity durations.
- Changing log storage, backups, recovery environments, or support providers.

When decommissioning a feature, handle remaining permissions, message channels, files, and data copies. Stopping an API does not automatically eliminate other access paths.

## 12. Common Pitfalls

| Pitfall | Consequence | Corrective Action |
|---|---|---|
| Marking only the Internet boundary | Misses internal privilege shifts and cross-org boundaries | Follow identities, data, and execution privileges |
| Equating trust boundaries with firewalls | Misses resource authorization and message validation | State changing assumptions and controls at receiving points |
| Trusting all data after login | Legitimate users perform out-of-scope actions | Authenticate and authorize per context |
| Trusting metadata from internal messages | Job follows tampered organization or permissions | Verify source and reconcile server-managed context |
| Ignoring outbound data direction | Exposes reports, secrets, or bearer links | Inspect return payloads, logging, and file delivery |
| Assuming long-stored data became trustworthy | Input data misused as instructions or identities | Preserve provenance and validate for intended use |
| Trusting permission states in backups | Restores revoked permissions | Specify policy reconciliation before serving |
| Recording boundaries without assigning owners | Nobody maintains configurations or evidence | Bind accountability to each enforcement point |
| Having checks without defining failure behavior | When dependencies fail, system auto-expands permissions | Specify and test behavior when verification fails |

## 13. Practice Exercise

A service lets users upload documents, places jobs onto a queue, processes content via a background task, and lets support staff view results upon customer request. The service uses an external login system, sends events to a log store, and has a separate recovery environment.

Perform the following:

1. Draw flows from upload through viewing results, adding support, logging, release, and recovery paths.
2. List each component's identity and where execution privileges change.
3. Mark at least six boundaries, stating the rationale for each point.
4. Choose one internal boundary and describe an abuse scenario despite an encrypted connection.
5. Write requirements for authentication, authorization, data, logging, and recovery; each with an owner and acceptance criteria.
6. Select the case where a user loses permissions while a job is queued; specify checkpoints and acceptable delay.
7. State evidence to collect and one change that would require re-evaluating that evidence.

The record must answer: at each transition point, which assertion is the receiver trusting, based on what evidence, within what scope, and how will it handle the assertion no longer holding true.
